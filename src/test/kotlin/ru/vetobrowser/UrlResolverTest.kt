package ru.vetobrowser

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class UrlResolverTest {
    @Test
    fun `keeps explicit http and https addresses`() {
        assertEquals("https://example.org/path?q=1", UrlResolver.resolve(" https://example.org/path?q=1 "))
        assertEquals("http://localhost:8080", UrlResolver.resolve("http://localhost:8080"))
    }

    @Test
    fun `adds https to a domain or local host`() {
        assertEquals("https://example.org", UrlResolver.resolve("example.org"))
        assertEquals("https://localhost:3000", UrlResolver.resolve("localhost:3000"))
        assertEquals("https://192.168.1.1/admin", UrlResolver.resolve("192.168.1.1/admin"))
    }

    @Test
    fun `converts plain words to a search query`() {
        assertEquals(
            "https://www.google.com/search?q=kotlin+desktop+browser",
            UrlResolver.resolve("kotlin desktop browser")
        )
    }

    @Test
    fun `allows only the internal about home destination`() {
        assertEquals("about:home", UrlResolver.resolve("ABOUT:HOME"))
        assertNull(UrlResolver.resolve("   "))
    }
}
