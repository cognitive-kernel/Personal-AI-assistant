(() => {
  "use strict";
  const core = window.autonomousEngineeringCore;
  if (!core || core.version !== 1) return;
  const { $, request, setMessage } = core;
  const form = $("cloud-provider-settings-form");
  if (!form) return;

  const status = $("cloud-provider-settings-status");
  const keyStatus = $("cloud-provider-key-status");
  const saveButton = $("save-cloud-provider-settings");
  const reloadButton = $("reload-cloud-provider-settings");

  function setStatus(message, kind) {
    status.textContent = message;
    status.dataset.kind = kind || "";
  }

  async function loadSettings() {
    reloadButton.disabled = true;
    try {
      const data = await request("cloud/provider-settings", {cache: "no-store"});
      $("cloud-provider-base-url").value = data.base_url || "https://api.openai.com/v1";
      $("cloud-provider-wire-api").value = data.wire_api === "chat" ? "chat" : "responses";
      $("cloud-provider-model").value = data.model || "";
      $("cloud-provider-context-length").value = String(data.context_length || "32768");
      $("cloud-provider-api-key").value = "";
      keyStatus.textContent = data.api_key_configured
        ? "کلید API در GitHub Secrets تنظیم شده است؛ مقدار آن قابل خواندن نیست."
        : "کلید API هنوز در GitHub Secrets تنظیم نشده است.";
      setStatus("تنظیمات اجرای ابری از GitHub بارگذاری شد.", "success");
    } catch (error) {
      setStatus(error.message || "خواندن تنظیمات اجرای ابری ناموفق بود.", "error");
    } finally {
      reloadButton.disabled = false;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saveButton.disabled) return;
    const contextLength = $("cloud-provider-context-length").value.trim();
    const payload = {
      base_url: $("cloud-provider-base-url").value.trim(),
      wire_api: $("cloud-provider-wire-api").value,
      model: $("cloud-provider-model").value.trim(),
      context_length: contextLength,
      api_key: $("cloud-provider-api-key").value
    };
    saveButton.disabled = true;
    setStatus("در حال اعتبارسنجی و ذخیرهٔ تنظیمات در GitHub…");
    try {
      const result = await request("cloud/provider-settings", {
        method: "POST",
        body: JSON.stringify(payload),
        timeoutMs: 60000
      });
      $("cloud-provider-api-key").value = "";
      keyStatus.textContent = "کلید API در GitHub Secrets ذخیره شده است؛ مقدار آن نمایش داده نمی‌شود.";
      setStatus(result.message || "تنظیمات اجرای ابری ذخیره شد.", "success");
    } catch (error) {
      setStatus(error.message || "ذخیرهٔ تنظیمات اجرای ابری ناموفق بود.", "error");
    } finally {
      saveButton.disabled = false;
    }
  });

  reloadButton.addEventListener("click", loadSettings);
  loadSettings();
})();
