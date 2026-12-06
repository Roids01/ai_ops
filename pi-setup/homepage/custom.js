(() => {
  const clean = () => {
    document
      .querySelectorAll('[data-name="Top Processes"] .truncate')
      .forEach((el) => {
        const t = el.textContent || "";
        const trimmed = t.replace(/\s*\([^)]*$/, "").trim();
        if (trimmed && trimmed !== t) el.textContent = trimmed;
      });
  };
  new MutationObserver(clean).observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  clean();
})();
