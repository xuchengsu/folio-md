(() => {
  const search = document.querySelector("#search");
  const cards = [...document.querySelectorAll(".note-card")];
  const count = document.querySelector("#note-count");
  const empty = document.querySelector("#empty-state");
  const clearTag = document.querySelector("#clear-tag");
  const params = new URLSearchParams(window.location.search);
  let activeTag = params.get("tag") || "";

  if (!search || cards.length === 0) return;
  search.value = params.get("q") || "";

  const refresh = () => {
    const query = search.value.trim().toLocaleLowerCase();
    let visible = 0;
    for (const card of cards) {
      const textMatch = (card.dataset.search || "").toLocaleLowerCase().includes(query);
      let tags = [];
      try { tags = JSON.parse(card.dataset.tags || "[]"); } catch (_) { tags = []; }
      const tagMatch = !activeTag || tags.includes(activeTag);
      const show = textMatch && tagMatch;
      card.hidden = !show;
      if (show) visible += 1;
    }
    count.textContent = `${visible} note${visible === 1 ? "" : "s"}`;
    empty.hidden = visible !== 0;
    clearTag.hidden = !activeTag;
    clearTag.textContent = activeTag ? `Clear “${activeTag}” filter` : "Clear tag filter";
  };

  document.addEventListener("click", (event) => {
    const tagLink = event.target.closest(".tag-filter");
    if (!tagLink) return;
    event.preventDefault();
    activeTag = tagLink.dataset.tag || "";
    const next = new URL(window.location.href);
    if (activeTag) next.searchParams.set("tag", activeTag);
    else next.searchParams.delete("tag");
    window.history.replaceState({}, "", next);
    refresh();
    document.querySelector("#note-list")?.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  clearTag?.addEventListener("click", () => {
    activeTag = "";
    const next = new URL(window.location.href);
    next.searchParams.delete("tag");
    window.history.replaceState({}, "", next);
    refresh();
  });
  search.addEventListener("input", refresh);
  refresh();
})();
