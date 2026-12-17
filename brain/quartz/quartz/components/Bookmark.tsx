import { QuartzComponent, QuartzComponentConstructor, QuartzComponentProps } from "./types"
// @ts-ignore
import script from "./scripts/bookmark.inline"
import { classNames } from "../util/lang"

// A star to bookmark the page, and a record of the pages each person visits, for the home
// page's shortcuts (bookmarked, recently visited, most visited). Both are kept in this
// browser only (localStorage): personal, never shared, gone if the browser data is cleared.

const Bookmark: QuartzComponent = ({ displayClass }: QuartzComponentProps) => (
  <button
    type="button"
    class={classNames(displayClass, "brain-bookmark")}
    aria-pressed="false"
    title="Bookmark this page (kept in this browser)"
  >
    <span class="brain-bookmark-star" aria-hidden="true">
      ☆
    </span>
    <span class="brain-bookmark-label">Bookmark</span>
  </button>
)

Bookmark.css = `
.brain-bookmark {
  display: inline-flex; align-items: center; gap: .35rem; margin: .25rem 0 .5rem;
  padding: .15rem .6rem; border: 1px solid var(--lightgray); border-radius: 999px;
  background: none; color: var(--darkgray); font: inherit; font-size: .85rem; cursor: pointer;
}
.brain-bookmark:hover { border-color: var(--secondary); color: var(--secondary); }
.brain-bookmark[aria-pressed="true"] { border-color: var(--secondary); color: var(--secondary); }
`
Bookmark.afterDOMLoaded = script

export default (() => Bookmark) satisfies QuartzComponentConstructor
