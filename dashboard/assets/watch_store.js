// Shared by the chart and the watchlist manager. Each list is local to this browser.
const watchKey = "northflow.watchlists.v1";
function readLists() {
  const raw = localStorage.getItem(watchKey);
  if (!raw) return [{name:"My watchlist",items:[]}];
  const lists = JSON.parse(raw);
  if (!Array.isArray(lists) || !lists.length || lists.some(list =>
      typeof list.name !== "string" || !Array.isArray(list.items))) throw Error("Unreadable lists");
  return lists;
}
function writeLists(lists) {localStorage.setItem(watchKey,JSON.stringify(lists));}
