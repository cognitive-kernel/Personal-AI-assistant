import os
import subprocess
import sys
from pathlib import Path


def test_llm_runtime_provider_service_installs_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "llm-runtime.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["LLM_RUNTIME_DB_PATH"] = str(database)
    probe = (
        "import sys, importlib.util; sys.path.insert(0, r'%s'); "
        "import llm_runtime; "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "from llm_runtime import ollama as ollama_runtime; assert callable(ollama_runtime.configure_runtime); "
        "from llm_runtime.urls import normalize_loopback_base_url,normalize_openai_base_url; "
        "from llm_runtime.transport import request_json; "
        "from llm_runtime.memory import _model_memory_estimate,recommended_context_tokens; "
        "from llm_runtime import usage_metrics; from llm_runtime.scripts import ollama_legacy_cleanup, ollama_temporary_context; "
        "assert callable(ollama_legacy_cleanup.main); assert callable(ollama_temporary_context.main); "
        "assert callable(_model_memory_estimate); assert callable(recommended_context_tokens); "
        "assert recommended_context_tokens(10000,{'weights_gib':1.0,'overhead_gib':0.5,'kv_cache_bytes_per_token_upper_bound':1048576},{},settings={},memory_budget_provider=lambda *_:4.0)==2560; "
        "assert callable(request_json); assert callable(llm_runtime.select_context_window); "
        "assert normalize_loopback_base_url('http://localhost:11434')=='http://127.0.0.1:11434'; "
        "assert normalize_openai_base_url('https://api.example.com/v1')=='https://api.example.com/v1'; "
        "assert usage_metrics.record_ollama_response(purpose='chat',model='test-model',response={'prompt_eval_count':2,'eval_count':3,'total_duration':100},task_id=5); "
        "events=usage_metrics.list_usage_events([5]); assert len(events)==1; "
        "assert events[0]['prompt_tokens']==2 and events[0]['completion_tokens']==3; "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "for optional in ('fastapi','pydantic','uvicorn','psutil'): assert importlib.util.find_spec(optional) is None, optional"
    ) % target
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=False, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, f"isolated smoke stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert database.is_file()


def test_server_extra_packages_standalone_api_entrypoint(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "server-install"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), ".[server]"],
        cwd=module_root,
        check=True,
        capture_output=True,
        text=True,
    )
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from importlib.metadata import distribution; "
        "entries = distribution('portable-llm-runtime').entry_points; "
        "assert any(entry.group == 'console_scripts' and entry.name == 'portable-llm-runtime' for entry in entries); "
        "from llm_runtime.api.app import create_app; "
        "assert callable(create_app)"
    )
    result = subprocess.run([sys.executable, "-I", "-S", "-c", probe], check=True, capture_output=True, text=True)
    assert result.returncode == 0
