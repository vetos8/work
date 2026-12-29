package ru.vetobrowser

import java.net.URLEncoder
import java.nio.charset.StandardCharsets

/** Converts a value typed into the address field into a URL safe for WebEngine. */
internal object UrlResolver {
    private const val SEARCH_URL = "https://www.google.com/search?q="
    private val explicitWebScheme = Regex("^(https?|ftp)://", RegexOption.IGNORE_CASE)
    private val hostLike = Regex(
        "^([a-zA-Z0-9-]+\\.)+[a-zA-Z]{2,}(:\\d{1,5})?([/?#].*)?$"
    )
    private val ipv4Like = Regex("^\\d{1,3}(?:\\.\\d{1,3}){3}(:\\d{1,5})?([/?#].*)?$")

    /**
     * A short phrase is treated as a search. Domain names, IPv4 addresses and localhost
     * are opened over HTTPS unless the user supplied a protocol.
     */
    fun resolve(input: String): String? {
        val value = input.trim()
        if (value.isEmpty()) return null

        if (explicitWebScheme.containsMatchIn(value)) return value
        if (value.startsWith("about:", ignoreCase = true)) return value.lowercase()
        if (value.any(Char::isWhitespace)) return search(value)

        val isLocalhost = value.equals("localhost", ignoreCase = true) ||
            value.startsWith("localhost:", ignoreCase = true) ||
            value.startsWith("localhost/", ignoreCase = true)

        return if (isLocalhost || hostLike.matches(value) || ipv4Like.matches(value)) {
            "https://$value"
        } else {
            search(value)
        }
    }

    private fun search(query: String): String =
        SEARCH_URL + URLEncoder.encode(query, StandardCharsets.UTF_8)
}
