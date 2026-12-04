const urlWithoutQueryAndFragment = (url) => url.split(/[?#]/)[0].toLowerCase();

const hostname = (url) => (URL.canParse(url) ? new URL(url).hostname : url);

// Tabs are duplicates when their URLs match ignoring case, query string, and
// fragment. Of each set, the active tab of the focused window is kept if it is
// in the set, otherwise the leftmost tab in the focused window, otherwise the
// leftmost tab in another window.
async function closeDuplicateTabs() {
  const [activeTab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true, windowType: "normal" });
  const tabs = await chrome.tabs.query({ windowType: "normal" });
  const inFocusedWindow = (tab) => tab.windowId === activeTab?.windowId;
  tabs.sort((a, b) => inFocusedWindow(b) - inFocusedWindow(a));
  const seenURLs = new Set(activeTab ? [urlWithoutQueryAndFragment(activeTab.url)] : []);
  const duplicateIds = [];
  for (const tab of tabs) {
    if (tab.id === activeTab?.id) continue;
    const url = urlWithoutQueryAndFragment(tab.url);
    if (seenURLs.has(url)) duplicateIds.push(tab.id);
    else seenURLs.add(url);
  }
  if (duplicateIds.length > 0) await chrome.tabs.remove(duplicateIds);
}

// Domains keep the order of their first tab. Tabs move only within a run of
// adjacent tabs with the same pinned state and tab group, so pinned tabs stay
// pinned and every tab stays in its group.
async function groupTabsByDomain(windowId) {
  const tabs = await chrome.tabs.query({ windowId });
  let start = 0;
  while (start < tabs.length) {
    let end = start + 1;
    while (end < tabs.length && tabs[end].pinned === tabs[start].pinned && tabs[end].groupId === tabs[start].groupId) end++;
    const run = tabs.slice(start, end);
    const hostnames = [...new Set(run.map((tab) => hostname(tab.url)))];
    const sorted = run.toSorted((a, b) => hostnames.indexOf(hostname(a.url)) - hostnames.indexOf(hostname(b.url)));
    if (sorted.some((tab, i) => tab.id !== run[i].id)) {
      await chrome.tabs.move(sorted.map((tab) => tab.id), { index: start });
    }
    start = end;
  }
}

chrome.action.onClicked.addListener(async () => {
  await closeDuplicateTabs();
  for (const window of await chrome.windows.getAll({ windowTypes: ["normal"] })) {
    await groupTabsByDomain(window.id);
  }
});
