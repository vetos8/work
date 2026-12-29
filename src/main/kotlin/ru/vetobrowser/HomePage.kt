package ru.vetobrowser

internal object HomePage {
    fun content(bookmarks: List<Bookmark>): String {
        val links = if (bookmarks.isEmpty()) {
            """
                <p class="empty">Закладки появятся здесь. Откройте страницу и нажмите ☆ в панели браузера.</p>
            """.trimIndent()
        } else {
            bookmarks.joinToString("\n") { bookmark ->
                """<a class="bookmark" href="${escapeAttribute(bookmark.url)}">${escapeHtml(bookmark.title)}</a>"""
            }
        }

        return """
            <!doctype html>
            <html lang="ru">
            <head>
              <meta charset="utf-8">
              <meta name="viewport" content="width=device-width, initial-scale=1">
              <title>Новая вкладка</title>
              <style>
                :root { color-scheme: dark; }
                * { box-sizing: border-box; }
                body {
                  margin: 0;
                  min-height: 100vh;
                  display: grid;
                  place-items: center;
                  background: radial-gradient(circle at top, #25305c, #10131f 55%, #090b12);
                  color: #f8fafc;
                  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
                }
                main { width: min(780px, 90vw); text-align: center; padding: 48px 24px; }
                .mark {
                  display: inline-grid; place-items: center; width: 70px; height: 70px;
                  border-radius: 22px; background: linear-gradient(135deg, #6d5dfc, #35b9f1);
                  font-size: 34px; font-weight: 800; box-shadow: 0 14px 38px #0007;
                }
                h1 { font-size: 34px; margin: 22px 0 8px; letter-spacing: -.6px; }
                .lead { color: #b8c1dd; font-size: 16px; margin: 0 0 34px; }
                .hint { color: #7e8aa9; font-size: 14px; margin-bottom: 32px; }
                .bookmarks { text-align: left; }
                h2 { font-size: 13px; color: #aeb8d5; text-transform: uppercase; letter-spacing: 1.3px; }
                .bookmark {
                  display: block; padding: 13px 15px; margin: 8px 0; border-radius: 12px;
                  color: #e9edff; text-decoration: none; background: #ffffff10;
                  border: 1px solid #ffffff12;
                }
                .bookmark:hover { background: #ffffff1d; border-color: #7186ff66; }
                .empty { color: #8490ad; font-size: 14px; }
              </style>
            </head>
            <body>
              <main>
                <div class="mark">V</div>
                <h1>Veto Browser</h1>
                <p class="lead">Быстрый путь к тому, что важно.</p>
                <p class="hint">Введите адрес сайта или поисковый запрос в строку сверху.</p>
                <section class="bookmarks">
                  <h2>Закладки</h2>
                  $links
                </section>
              </main>
            </body>
            </html>
        """.trimIndent()
    }

    private fun escapeHtml(value: String): String = value
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\"", "&quot;")
        .replace("'", "&#39;")

    private fun escapeAttribute(value: String): String = escapeHtml(value)
}
