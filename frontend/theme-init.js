(function () {
    try {
        var saved = localStorage.getItem('color-scheme');
        var meta = document.querySelector('meta[name="color-scheme"]');
        if (meta && (saved === 'dark' || saved === 'light')) {
            meta.content = saved;
            document.documentElement.dataset.theme = saved;
        }
    } catch (_) {
        // Storage unavailable (e.g. private browsing restrictions): fallback to OS preference
    }
})();
