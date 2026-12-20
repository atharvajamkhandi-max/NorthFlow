function companyMark(symbol) {
  const mark = document.createElement("span");
  mark.className = "company-mark";
  mark.setAttribute("aria-hidden", "true");
  mark.textContent = symbol.slice(0, 2);
  const image = document.createElement("img");
  image.alt = "";
  image.loading = "lazy";
  image.referrerPolicy = "no-referrer";
  image.onload = () => mark.replaceChildren(image);
  image.src = "https://images.dhan.co/symbol/" + encodeURIComponent(symbol) + ".png";
  return mark;
}
