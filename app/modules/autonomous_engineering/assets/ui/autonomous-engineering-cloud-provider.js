(() => {
  "use strict";
  const core = window.autonomousEngineeringCore;
  if (!core || core.version !== 1) return;
  const { $, request } = core;
  const form = $("cloud-provider-form");
  if (!form) return;
  const saveButton = $("save-cloud-provider");
  const state = $("cloud-provider-state");

  async function loadSettings() {
    try {
      const result = await request("cloud/provider-settings");
      $("cloud-provider-base-url").value = result.base_url || "https://api.openai.com/v1";
      $("cloud-provider-wire-api").value = result.wire_api || "responses";
      $("cloud-provider-model").value = result.model || "";
      $("cloud-provider-context").value = result.context_length || "32768";
      state.textContent = result.api_key_configured
        ? "تنظیمات ابری موجود است؛ کلید API ذخیره شده است."
        : "هنوز تأمین‌کنندهٔ ابری تنظیم نشده؛ Ollama رایگان پیش‌فرض فعال است.";
    } catch (error) {
      state.textContent = error.message || "خواندن تنظیمات ابری ناموفق بود.";
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saveButton.disabled) return;
    saveButton.disabled = true;
    state.textContent = "در حال ذخیرهٔ تنظیمات و کلید در GitHub…";
    try {
      const result = await request("cloud/provider-settings", {
        method: "POST",
        body: JSON.stringify({
          base_url: $("cloud-provider-base-url").value.trim(),
          wire_api: $("cloud-provider-wire-api").value,
          model: $("cloud-provider-model").value.trim(),
          context_length: String($("cloud-provider-context").value),
          api_key: $("cloud-provider-api-key").value
        })
      });
      $("cloud-provider-api-key").value = "";
      state.textContent = result.message || "تنظیمات تأمین‌کنندهٔ ابری ذخیره شد.";
    } catch (error) {
      state.textContent = error.message || "ذخیرهٔ تنظیمات تأمین‌کنندهٔ ابری ناموفق بود.";
    } finally {
      saveButton.disabled = false;
    }
  });

  loadSettings();
})();