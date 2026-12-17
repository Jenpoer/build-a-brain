// Visits and bookmarks, kept in this browser (localStorage), for the home page's shortcuts.
// brain-visits: { slug: { n: visits, t: last visit (ms) } }; brain-bookmarks: [slug, ...]

const VISITS = "brain-visits"
const BOOKMARKS = "brain-bookmarks"

function read<T>(key: string, fallback: T): T {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "") ?? fallback
  } catch {
    return fallback
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    // storage full or blocked: shortcuts just stay as they were
  }
}

document.addEventListener("nav", (e: CustomEventMap["nav"]) => {
  const slug = e.detail.url as string
  if (slug && slug !== "index" && !slug.startsWith("tags/")) {
    const visits = read<Record<string, { n: number; t: number }>>(VISITS, {})
    const v = visits[slug] ?? { n: 0, t: 0 }
    visits[slug] = { n: v.n + 1, t: Date.now() }
    write(VISITS, visits)
  }
  for (const button of document.querySelectorAll<HTMLButtonElement>(".brain-bookmark")) {
    const show = () => {
      const on = read<string[]>(BOOKMARKS, []).includes(slug)
      button.setAttribute("aria-pressed", String(on))
      button.querySelector(".brain-bookmark-star")!.textContent = on ? "★" : "☆"
      button.querySelector(".brain-bookmark-label")!.textContent = on ? "Bookmarked" : "Bookmark"
    }
    const toggle = () => {
      const marks = read<string[]>(BOOKMARKS, [])
      write(BOOKMARKS, marks.includes(slug) ? marks.filter((s) => s !== slug) : [slug, ...marks])
      show()
    }
    show()
    button.addEventListener("click", toggle)
    window.addCleanup(() => button.removeEventListener("click", toggle))
  }
})
