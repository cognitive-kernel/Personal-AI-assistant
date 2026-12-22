(() => {
  "use strict";
  const core = window.autonomousEngineeringCore;
  const status = window.autonomousEngineeringStatus;
  if (!core || core.version !== 1 || !status || status.version !== 1) return;
  const { $, request, setMessage } = core;
  const saveButton = $("save-agent-settings");
  const settingsForm = $("agent-settings-form");
  const taskForm = $("agent-task-form");
  const taskButton = $("send-agent-task");
  const cloudTaskButton = $("send-cloud-task");
  const clearQueueButton = $("clear-agent-queue");
  const dispatchButton = $("dispatch-agent");
  const cancelButton = $("cancel-agent");
  const pauseButton = $("pause-agent");
  const resumeButton = $("resume-agent");
  let settingsSaving = false;
  settingsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (settingsSaving) return;
    settingsSaving = true;
    saveButton.disabled = true;
    const submittedEdits = status.captureSettingsEdits();
    const customModel = $("custom-model").value.trim();
    const model = customModel || $("ollama-model").value;
    const intervalHours = Number($("interval-hours").value);
    const executionMode = $("execution-mode").value;
    setMessage("در حال ذخیرهٔ مدل و حالت اجرای عامل در تنظیمات مخزن GitHub…");
    try {
      const result = await request("settings", {
        method: "POST",
        body: JSON.stringify({model, interval_hours: intervalHours, execution_mode: executionMode})
      });
      status.acknowledgeSettings(submittedEdits);
      await status.refresh(true);
      setMessage(result.message || "تنظیمات ذخیره شد.", "success");
    } catch (error) {
      const detail = error.message || "ذخیرهٔ تنظیمات ناموفق بود.";
      await status.refresh(true);
      setMessage(detail, "error");
    } finally {
      saveButton.disabled = false;
      settingsSaving = false;
    }
  });
  const pullModelButton = $("pull-model");
  const pullModelStatus = $("model-pull-status");
  let modelPullActive = false;
  let stopModelPullPolling = null;
  let cancelModelPullMonitor = null;
  function monitorModelPull(jobId) {
    return new Promise((resolve, reject) => {
      let failures = 0;
      let settled = false;
      let pollerStop = null;
      const finish = (error, state) => {
        if (settled) return;
        settled = true;
        if (pollerStop) pollerStop();
        if (stopModelPullPolling === pollerStop) stopModelPullPolling = null;
        if (cancelModelPullMonitor === cancel) cancelModelPullMonitor = null;
        modelPullActive = false;
        if (error) reject(error);
        else resolve(state || null);
      };
      const cancel = () => finish(null, null);
      cancelModelPullMonitor = cancel;
      pollerStop = core.startPolling({
        intervalMs: 1500,
        maxIntervalMs: 15000,
        jitterRatio: 0.2,
        refresh: async () => {
          if (!modelPullActive) {
            finish(null, null);
            return true;
          }
          try {
            const state = await request(
              "models/pull/" + encodeURIComponent(jobId),
              {timeoutMs: 15000}
            );
            failures = 0;
            if (!state || !["queued", "running", "completed", "failed"].includes(state.status)) {
              throw new Error("وضعیت دریافت مدل از سرویس معتبر نیست.");
            }
            const percent = Number.isSafeInteger(state.progress) ? " · " + state.progress + "%" : "";
            pullModelStatus.textContent = String(state.message || "در حال دریافت مدل…") + percent;
            if (state.status === "completed") {
              pullModelStatus.textContent = "مدل " + state.model + " با موفقیت نصب شد؛ در حال بازخوانی فهرست مدل‌ها…";
              await status.refresh(true);
              setMessage(pullModelStatus.textContent, "success");
              finish(null, state);
            } else if (state.status === "failed") {
              finish(new Error(state.error || state.message || "دانلود مدل ناموفق بود."));
            }
            return true;
          } catch (error) {
            failures += 1;
            if (failures >= 5) {
              finish(error);
              return true;
            }
            pullModelStatus.textContent =
              "ارتباط با سرویس دریافت مدل موقتاً ناموفق بود؛ تلاش مجدد " + failures + " از 5.";
            return false;
          }
        }
      });
      stopModelPullPolling = pollerStop;
    });
  }
  pullModelButton.addEventListener("click", async () => {
    if (modelPullActive) return;
    const model = $("custom-model").value.trim() || $("ollama-model").value;
    if (!model) {
      pullModelStatus.textContent = "ابتدا شناسهٔ مدل را وارد یا از فهرست انتخاب کنید.";
      return;
    }
    if (!window.confirm("مدل «" + model + "» از طریق سرویس محلی Ollama دریافت شود؟ حجم دانلود ممکن است زیاد باشد.")) return;
    modelPullActive = true;
    pullModelButton.disabled = true;
    pullModelStatus.textContent = "در حال ایجاد عملیات دانلود مدل…";
    try {
      const job = await request("models/pull", {
        method: "POST",
        body: JSON.stringify({model})
      });
      const finalState = await monitorModelPull(job.job_id);
      if (!finalState) return;
    } catch (error) {
      modelPullActive = false;
      pullModelStatus.textContent = error.message || "دانلود مدل ناموفق بود.";
      setMessage(pullModelStatus.textContent, "error");
    } finally {
      pullModelButton.disabled = false;
    }
  });
  const setupBrokerButton = $("setup-state-broker");
  let brokerSetupActive = false;
  setupBrokerButton.addEventListener("click", async () => {
    if (brokerSetupActive || setupBrokerButton.disabled) return;
    brokerSetupActive = true;
    setupBrokerButton.disabled = true;
    const nativeState = setupBrokerButton.dataset.nativeState === "true";
    setupBrokerButton.textContent = nativeState ? "در حال بررسی فضای بومی…" : "در حال راه‌اندازی سرویس محلی…";
    setMessage(nativeState ? "فضای بومی با حساب فعلی بررسی می‌شود؛ نیازی به نصب سرویس یا مجوز مدیر نیست." : "درخواست نصب/ترمیم Broker ارسال شد؛ در صورت نیاز، پنجرهٔ تأیید مدیر سیستم را تأیید کنید.");
    try {
      const result = await request("broker/setup", {
        method: "POST",
        timeoutMs: 300000
      });
      try { await status.refresh(true); } catch (_) {}
      setMessage(result.message || "سرویس Broker آماده شد.", "success");
    } catch (error) {
      try { await status.refresh(true); } catch (_) {}
      setMessage(error.message || "راه‌اندازی Broker ناموفق بود.", "error");
      if (error.ambiguous || error.retryable) {
        setupBrokerButton.disabled = true;
      } else {
        setupBrokerButton.disabled = false;
      }
    } finally {
      brokerSetupActive = false;
      setupBrokerButton.textContent = setupBrokerButton.dataset.nativeState === "true" ? "راه‌اندازی فضای وضعیت بومی" : "راه‌اندازی یا ترمیم فضای ثبت پیشرفت";
    }
  });

  const migrationButton = $("stage-native-migration");
  let migrationActive = false;
  migrationButton.addEventListener("click", async () => {
    if (migrationActive || migrationButton.disabled) return;
    if (!window.confirm("نسخهٔ بررسی‌شده از وضعیت قدیمی ایجاد شود؟ مسیر فعال، سرویس و داده‌های قبلی تغییر نمی‌کنند.")) return;
    migrationActive = true;
    migrationButton.disabled = true;
    setMessage("در حال بررسی توقف اجرا، مالکیت قفل‌ها و تهیهٔ نسخه مهاجرت…");
    try {
      const result = await request("state/migration/stage", {method: "POST", timeoutMs: 300000});
      setMessage(result.message || "نسخهٔ مهاجرت آماده شد؛ فعال‌سازی هنوز انجام نشده است.", "success");
    } catch (error) {
      setMessage(error.message || "مهاجرت متوقف شد؛ وضعیت قبلی حفظ شده است.", "error");
    } finally {
      migrationActive = false;
      try { await status.refresh(true); } catch (_) {}
    }
  });

  taskForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!status.canStartManualTask()) {
      setMessage(
        status.getPendingWork() && status.getPendingWork().blocked
          ? "کار پایدار قبلی یا checkpoint هنوز تعیین‌تکلیف نشده است؛ برای ادامه، از دکمهٔ اجرای بدون متن استفاده کنید."
          : "وضعیت پایدار برای ارسال وظیفهٔ جدید آماده نیست؛ پس از به‌روزرسانی وضعیت دوباره تلاش کنید.",
        "error"
      );
      return;
    }
    const task = $("manual-task").value.trim();
    if (!task) {
      setMessage("ابتدا متن وظیفه را وارد کنید.", "error");
      return;
    }
    if (task.length > 2000 || task.includes(String.fromCharCode(0))) {
      setMessage("متن وظیفه نامعتبر یا طولانی است.", "error");
      return;
    }
    status.setDispatchSubmitting(true);
    taskButton.disabled = true;
    dispatchButton.disabled = true;
    setMessage("در حال ارسال وظیفه به عامل محلی و درخواست شروع چرخه…");
    try {
      const result = await request("dispatch", {
        method: "POST",
        body: JSON.stringify({task})
      });
      status.lockDispatchVisibilityWindow();
      $("manual-task").value = "";
      await status.refresh(true);
      setMessage((result.message || "وظیفه برای عامل ارسال شد.") + (result.correlation_id ? " · شناسهٔ پیگیری: " + result.correlation_id : ""), "success");
    } catch (error) {
      if (error.ambiguous || (error.status >= 500 && !error.retryable)) status.lockDispatchVisibilityWindow();
      const detail = error.message || "ارسال وظیفه ناموفق بود.";
      await status.refresh(true);
      setMessage(detail, "error");
    } finally {
      status.setDispatchSubmitting(false);
      status.syncDispatchControls();
    }
  });
  cloudTaskButton.addEventListener("click", async () => {
    if (cloudTaskButton.disabled) return;
    const task = $("manual-task").value.trim();
    if (!task) {
      setMessage("ابتدا متن وظیفهٔ ابری را وارد کنید.", "error");
      return;
    }
    if (task.length > 20000 || task.includes(String.fromCharCode(0))) {
      setMessage("متن وظیفهٔ ابری باید حداکثر ۲۰۰۰۰ نویسه و بدون کاراکتر نامعتبر باشد.", "error");
      return;
    }
    cloudTaskButton.disabled = true;
    setMessage("در حال ارسال دستور به Runner ابری GitHub؛ این اجرا به Ollama محلی وابسته نیست…");
    try {
      const model = $("cloud-model").value.trim();
      const result = await request("cloud/dispatch", {
        method: "POST",
        body: JSON.stringify({task, model})
      });
      $("manual-task").value = "";
      setMessage(result.message || "وظیفه به اجرای ابری ارسال شد.", "success");
    } catch (error) {
      setMessage(error.message || "ارسال وظیفه به اجرای ابری ناموفق بود.", "error");
    } finally {
      cloudTaskButton.disabled = false;
    }
  });
  clearQueueButton.addEventListener("click", async () => {
    if (clearQueueButton.disabled) return;
    if (!window.confirm("همهٔ کارهای ذخیره‌شده و checkpointهای قبلی از صف حذف شوند؟ نسخهٔ آن‌ها در آرشیو محلی Runner می‌ماند. پس از پایان موفق درخواست، می‌توانید کار جدید ثبت کنید.")) return;
    status.setDispatchSubmitting(true);
    try {
      const result = await request("tasks/clear", {
        method: "POST",
        body: JSON.stringify({confirm: true})
      });
      status.lockDispatchVisibilityWindow();
      await status.refresh(true);
      setMessage(result.message, "success");
    } catch (error) {
      if (error.ambiguous || (error.status >= 500 && !error.retryable)) status.lockDispatchVisibilityWindow();
      await status.refresh(true);
      setMessage(error.message || "حذف کارها از صف ناموفق بود.", "error");
    } finally {
      status.setDispatchSubmitting(false);
    }
  });
  dispatchButton.addEventListener("click", async () => {
    if (!status.canStartDispatch()) return;
    status.setDispatchSubmitting(true);
    dispatchButton.disabled = true;
    taskButton.disabled = true;
    setMessage("در حال ارسال درخواست اجرای Workflow به GitHub…");
    try {
      const result = await request("dispatch", {method: "POST"});
      status.lockDispatchVisibilityWindow();
      await status.refresh(true);
      setMessage((result.message || "درخواست ارسال شد.") + (result.correlation_id ? " · شناسهٔ پیگیری: " + result.correlation_id : ""), "success");
    } catch (error) {
      if (error.ambiguous || (error.status >= 500 && !error.retryable)) status.lockDispatchVisibilityWindow();
      const detail = error.message || "ارسال درخواست ناموفق بود.";
      await status.refresh(true);
      setMessage(detail, "error");
    } finally {
      status.setDispatchSubmitting(false);
      status.syncDispatchControls();
    }
  });
  pauseButton.addEventListener("click", async () => {
    pauseButton.disabled = true;
    try {
      const result = await request("pause", {method: "POST"});
      await status.refresh(true);
      setMessage(result.message || "توقف ایمن ثبت شد.", "success");
    } catch (error) {
      const detail = error.message || "توقف ایمن ثبت نشد.";
      await status.refresh(true);
      setMessage(detail, "error");
    }
  });
  resumeButton.addEventListener("click", async () => {
    resumeButton.disabled = true;
    try {
      const result = await request("resume", {method: "POST"});
      status.lockDispatchVisibilityWindow();
      await status.refresh(true);
      setMessage((result.message || "ادامهٔ صف درخواست شد.") + (result.correlation_id ? " · شناسهٔ پیگیری: " + result.correlation_id : ""), "success");
    } catch (error) {
      if (error.ambiguous || (error.status >= 500 && !error.retryable)) status.lockDispatchVisibilityWindow();
      const detail = error.message || "ادامهٔ صف ثبت نشد.";
      await status.refresh(true);
      setMessage(detail, "error");
    }
  });
  cancelButton.addEventListener("click", async () => {
    const runId = status.getActiveRunId();
    if (!Number.isSafeInteger(runId) || runId <= 0) {
      setMessage("شناسهٔ اجرای فعال در snapshot معتبر نیست؛ ابتدا وضعیت را بازخوانی کنید.", "error");
      return;
    }
    if (!window.confirm("فقط اجرای فعال #" + runId + " در GitHub Actions لغو شود؟")) return;
    cancelButton.disabled = true;
    try {
      const result = await request("cancel", {
        method: "POST",
        body: JSON.stringify({run_id: runId})
      });
      await status.refresh(true);
      setMessage(result.message || ("درخواست لغو اجرای #" + runId + " ارسال شد."), "success");
    } catch (error) {
      const detail = error.message || "لغو اجرای انتخاب‌شده ناموفق بود.";
      await status.refresh(true);
      setMessage(detail, "error");
    }
  });


  function stop() {
    if (cancelModelPullMonitor) cancelModelPullMonitor();
    else if (stopModelPullPolling) stopModelPullPolling();
    cancelModelPullMonitor = null;
    stopModelPullPolling = null;
    modelPullActive = false;
  }
  window.autonomousEngineeringControls = Object.freeze({version: 1, stop});
})();
