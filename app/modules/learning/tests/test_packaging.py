import os
import subprocess
import sys
from pathlib import Path


def test_learning_rubric_installs_without_host(tmp_path):
    root=Path(__file__).resolve().parents[1]
    target=tmp_path/"target"; target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import learning_module; from learning_module import assessment_review,retained_knowledge; assert learning_module.score_with_rubric; assert callable(assessment_review.review_assessment_attempt); assert callable(assessment_review.get_assessment_review); assert callable(retained_knowledge.get_retained_knowledge_item); from learning_module.domain import costs, evidence_gate, prompt_registry, curricula, curricula_expansion; assert curricula.CURRICULA and callable(curricula_expansion.extend_curricula); assert callable(costs.estimate_usage_cost); assert callable(evidence_gate.evaluate_lesson_evidence); assert callable(prompt_registry.fingerprint_prompt); from pathlib import Path; ui_assets = Path(learning_module.__file__).parent / "assets" / "ui"; assert (ui_assets / "learning.js").is_file(); assert (ui_assets / "learning-candidates.js").is_file(); assert not any(name == 'app' or name.startswith('app.') for name in sys.modules)" % target],check=True,capture_output=True,text=True,env=env)
