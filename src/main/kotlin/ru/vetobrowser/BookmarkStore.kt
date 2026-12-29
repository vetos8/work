package ru.vetobrowser

import java.util.prefs.Preferences

internal data class Bookmark(val title: String, val url: String)

/** Small local bookmark store; data is saved in the operating system's user preferences. */
internal class BookmarkStore {
    private val preferences = Preferences.userRoot().node("ru/vetobrowser")
    private val bookmarks = mutableListOf<Bookmark>()

    init {
        preferences.get(STORAGE_KEY, "")
            .lineSequence()
            .mapNotNull(::decode)
            .distinctBy { it.url }
            .forEach(bookmarks::add)
    }

    fun all(): List<Bookmark> = bookmarks.toList()

    fun add(title: String, url: String) {
        if (url.isBlank() || bookmarks.any { it.url == url }) return
        bookmarks += Bookmark(title.ifBlank { url }, url)
        save()
    }

    fun clear() {
        bookmarks.clear()
        save()
    }

    fun flush() {
        runCatching { preferences.flush() }
    }

    private fun save() {
        val encoded = bookmarks.joinToString("\n", transform = ::encode)
        preferences.put(STORAGE_KEY, encoded)
    }

    private fun encode(bookmark: Bookmark): String =
        "${bookmark.title.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")}\t${bookmark.url}"

    private fun decode(value: String): Bookmark? {
        val separator = value.indexOf('\t')
        if (separator <= 0 || separator == value.lastIndex) return null
        val title = value.substring(0, separator)
            .replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace("\\\\", "\\")
        val url = value.substring(separator + 1)
        return if (url.startsWith("http://") || url.startsWith("https://")) Bookmark(title, url) else null
    }

    private companion object {
        const val STORAGE_KEY = "bookmarks"
    }
}
