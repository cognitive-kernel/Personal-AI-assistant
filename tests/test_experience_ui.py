from pathlib import Path


def test_experience_memory_ui_is_module_owned_and_renders_untrusted_data_safely():
    root = Path(__file__).parents[1]
    page = (root / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assets = root / "app" / "modules" / "experience" / "assets" / "ui"
    markup = (assets / "experience.html").read_text(encoding="utf-8")
    script = (assets / "experience.js").read_text(encoding="utf-8")

    assert 'id="experience-memory-section"' in page
    assert '<script src="/api/experiences/ui.js" defer></script>' in page
    assert 'id="experience-create-form"' in markup
    assert 'id="experience-refresh"' in markup
    assert 'id="experience-search-form"' in markup
    assert 'id="experience-auto-capture-section"' in markup
    assert 'id="experience-auto-capture-confirm"' in markup
    assert 'به‌صورت پیش‌فرض خاموش است' in markup
    assert 'id="experience-list"' in markup
    assert '"/api/experiences/auto-capture/consent"' in script
    assert 'method:"POST",body:JSON.stringify({confirm:true})' in script
    assert 'method:"DELETE"' in script
    assert '"/api/experiences?limit=100"' in script
    assert '"/api/experiences/search?query="+encodeURIComponent(query)' in script
    assert '"/api/experiences/"+item.id+"/versions"' in script
    assert '"/api/experiences/"+item.id' in script
    assert '"/api/experiences/"+item.id+"/run-test"' in script
    assert 'source_code:sourceInput.value' in script
    assert 'حداقل یک assert داشته باشد' in script
    assert 'source_evidence:sourceEvidence,test_plan:testPlan,takeaway:takeawayInput.value' in script
    assert 'link.rel="noopener noreferrer"' in script
    assert 'source.protocol!=="https:"' in script
    assert 'item.status==="verified"' in script
    assert 'نتایج آزمون ثبت‌شده' in script
    assert 'innerHTML' not in page and 'innerHTML' not in markup and 'innerHTML' not in script

    core = (root / "app" / "static" / "dashboard-core.js").read_text(encoding="utf-8")
    assert '<script src="/static/dashboard-core.js"></script>' in page
    assert 'node.textContent = text' in core
    assert 'innerHTML' not in core


def test_experience_feedback_ui_exposes_explicit_ranking_controls():
    root = Path(__file__).parents[1]
    script = (root / "app" / "modules" / "experience" / "assets" / "ui" / "experience.js").read_text(
        encoding="utf-8"
    )
    assert 'بازخورد برای بهبود رتبه‌بندی بازیابی' in script
    assert 'مفید بود' in script
    assert 'مفید نبود' in script
    assert 'پاک‌کردن رأی' in script
    assert '"/api/experiences/"+item.id+"/feedback"' in script
    assert 'changes_verification' not in script
