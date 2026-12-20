// Copies the report text to the clipboard.
for (const button of document.querySelectorAll("button.copy")) {
  const status = button.nextElementSibling;
  button.addEventListener("click", async () => {
    const text = document.getElementById(button.dataset.target).value;
    try {
      await navigator.clipboard.writeText(text);
      status.textContent = "Report text copied.";
    } catch {
      status.textContent = "Copying failed. Select the text and copy it yourself.";
    }
  });
}
