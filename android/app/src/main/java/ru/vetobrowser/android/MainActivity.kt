package ru.vetobrowser.android

import android.app.Application
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.webkit.URLUtil
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.ArrowForward
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkAdd
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.Divider
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color as ComposeColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.AndroidViewModel
import java.net.URLEncoder
import java.nio.charset.StandardCharsets
import java.util.UUID

private const val HOME_URL = "file:///android_asset/start.html"
private const val HOME_ADDRESS = "about:home"
private const val BOOKMARKS_KEY = "bookmarks"

class MainActivity : ComponentActivity() {
    private val browserViewModel: BrowserViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG)
        setContent {
            VetoBrowserTheme {
                BrowserScreen(browserViewModel)
            }
        }
    }
}

data class Bookmark(val title: String, val url: String)

data class BrowserTab(
    val id: String,
    val history: List<String> = listOf(HOME_URL),
    val historyIndex: Int = 0,
    val title: String = "Новая вкладка",
    val isLoading: Boolean = false,
    val progress: Int = 0,
    val requestVersion: Long = 0L
) {
    val currentUrl: String
        get() = history.getOrElse(historyIndex) { HOME_URL }

    val canGoBack: Boolean
        get() = historyIndex > 0

    val canGoForward: Boolean
        get() = historyIndex < history.lastIndex
}

data class BrowserUiState(
    val tabs: List<BrowserTab>,
    val activeTabId: String,
    val bookmarks: List<Bookmark>
) {
    val activeTab: BrowserTab
        get() = tabs.first { it.id == activeTabId }
}

class BrowserViewModel(application: Application) : AndroidViewModel(application) {
    private val preferences = application.getSharedPreferences("veto_browser", Context.MODE_PRIVATE)

    var uiState by mutableStateOf(
        BrowserUiState(
            tabs = listOf(newTab()),
            activeTabId = "",
            bookmarks = loadBookmarks()
        )
    )
        private set

    init {
        uiState = uiState.copy(activeTabId = uiState.tabs.first().id)
    }

    fun selectTab(id: String) {
        if (uiState.tabs.any { it.id == id }) {
            uiState = uiState.copy(activeTabId = id)
        }
    }

    fun addTab(): String {
        val tab = newTab()
        uiState = uiState.copy(tabs = uiState.tabs + tab, activeTabId = tab.id)
        return tab.id
    }

    fun closeTab(id: String) {
        val remaining = uiState.tabs.filterNot { it.id == id }
        if (remaining.isEmpty()) {
            val tab = newTab()
            uiState = uiState.copy(tabs = listOf(tab), activeTabId = tab.id)
            return
        }
        val nextActive = if (uiState.activeTabId == id) remaining.last().id else uiState.activeTabId
        uiState = uiState.copy(tabs = remaining, activeTabId = nextActive)
    }

    fun navigateFromAddress(address: String) {
        BrowserAddress.resolve(address)?.let(::navigate)
    }

    fun navigate(url: String) {
        updateActive { tab ->
            val history = tab.history.take(tab.historyIndex + 1) + url
            tab.copy(
                history = history,
                historyIndex = history.lastIndex,
                isLoading = true,
                progress = 0,
                requestVersion = tab.requestVersion + 1
            )
        }
    }

    fun goBack() {
        updateActive { tab ->
            if (tab.canGoBack) tab.copy(
                historyIndex = tab.historyIndex - 1,
                isLoading = true,
                progress = 0,
                requestVersion = tab.requestVersion + 1
            ) else tab
        }
    }

    fun goForward() {
        updateActive { tab ->
            if (tab.canGoForward) tab.copy(
                historyIndex = tab.historyIndex + 1,
                isLoading = true,
                progress = 0,
                requestVersion = tab.requestVersion + 1
            ) else tab
        }
    }

    fun reload() {
        updateActive { tab -> tab.copy(isLoading = true, progress = 0, requestVersion = tab.requestVersion + 1) }
    }

    fun goHome() = navigate(HOME_URL)

    fun pageStarted(tabId: String) {
        updateTab(tabId) { it.copy(isLoading = true, progress = 0) }
    }

    fun pageProgress(tabId: String, progress: Int) {
        updateTab(tabId) { it.copy(isLoading = true, progress = progress.coerceIn(0, 100)) }
    }

    fun pageFinished(tabId: String, url: String) {
        updateTab(tabId) { tab ->
            if (url == tab.currentUrl) {
                tab.copy(isLoading = false, progress = 100)
            } else {
                val history = tab.history.take(tab.historyIndex + 1) + url
                tab.copy(
                    history = history,
                    historyIndex = history.lastIndex,
                    isLoading = false,
                    progress = 100
                )
            }
        }
    }

    fun pageFailed(tabId: String) {
        updateTab(tabId) { it.copy(isLoading = false) }
    }

    fun updateTitle(tabId: String, title: String) {
        if (title.isNotBlank()) updateTab(tabId) { it.copy(title = title.take(36)) }
    }

    fun addCurrentBookmark() {
        val tab = uiState.activeTab
        if (tab.currentUrl == HOME_URL || uiState.bookmarks.any { it.url == tab.currentUrl }) return
        val title = tab.title.ifBlank { displayAddress(tab.currentUrl) }
        val bookmarks = uiState.bookmarks + Bookmark(title, tab.currentUrl)
        saveBookmarks(bookmarks)
        uiState = uiState.copy(bookmarks = bookmarks)
    }

    fun clearBookmarks() {
        saveBookmarks(emptyList())
        uiState = uiState.copy(bookmarks = emptyList())
    }

    private fun updateActive(transform: (BrowserTab) -> BrowserTab) {
        updateTab(uiState.activeTabId, transform)
    }

    private fun updateTab(id: String, transform: (BrowserTab) -> BrowserTab) {
        uiState = uiState.copy(tabs = uiState.tabs.map { if (it.id == id) transform(it) else it })
    }

    private fun loadBookmarks(): List<Bookmark> {
        return preferences.getStringSet(BOOKMARKS_KEY, emptySet()).orEmpty()
            .mapNotNull { encoded ->
                val separator = encoded.indexOf('\t')
                if (separator > 0 && separator < encoded.lastIndex) {
                    Bookmark(encoded.substring(0, separator), encoded.substring(separator + 1))
                } else {
                    null
                }
            }
            .sortedBy { it.title.lowercase() }
    }

    private fun saveBookmarks(bookmarks: List<Bookmark>) {
        preferences.edit()
            .putStringSet(BOOKMARKS_KEY, bookmarks.map { "${it.title}\t${it.url}" }.toSet())
            .apply()
    }

    private companion object {
        fun newTab() = BrowserTab(id = UUID.randomUUID().toString())
    }
}

private object BrowserAddress {
    private const val SEARCH_URL = "https://www.google.com/search?q="

    fun resolve(input: String): String? {
        val value = input.trim()
        if (value.isEmpty()) return null
        if (value.equals(HOME_ADDRESS, ignoreCase = true)) return HOME_URL
        if (value.startsWith("http://", true) || value.startsWith("https://", true)) return value

        val isLocal = value.equals("localhost", true) || value.startsWith("localhost:", true)
        val looksLikeAddress = isLocal || value.contains('.')
        return if (value.any(Char::isWhitespace) || !looksLikeAddress) {
            SEARCH_URL + URLEncoder.encode(value, StandardCharsets.UTF_8.toString())
        } else {
            "https://$value"
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun BrowserScreen(viewModel: BrowserViewModel) {
    val state = viewModel.uiState
    val activeTab = state.activeTab
    var address by remember(activeTab.id, activeTab.currentUrl) {
        mutableStateOf(if (activeTab.currentUrl == HOME_URL) HOME_ADDRESS else activeTab.currentUrl)
    }
    var bookmarksVisible by remember { mutableStateOf(false) }

    BackHandler(enabled = activeTab.canGoBack) { viewModel.goBack() }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(modifier = Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                verticalAlignment = Alignment.CenterVertically
            ) {
                state.tabs.forEach { tab ->
                    Tab(
                        selected = tab.id == activeTab.id,
                        onClick = { viewModel.selectTab(tab.id) },
                        text = {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(
                                    text = tab.title,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.width(118.dp)
                                )
                                if (state.tabs.size > 1) {
                                    IconButton(
                                        onClick = { viewModel.closeTab(tab.id) },
                                        modifier = Modifier.height(30.dp)
                                    ) {
                                        Icon(Icons.Default.Close, contentDescription = "Закрыть вкладку")
                                    }
                                }
                            }
                        }
                    )
                }
                IconButton(onClick = { viewModel.addTab() }) {
                    Icon(Icons.Default.Add, contentDescription = "Новая вкладка")
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                IconButton(onClick = viewModel::goBack, enabled = activeTab.canGoBack) {
                    Icon(Icons.Default.ArrowBack, contentDescription = "Назад")
                }
                IconButton(onClick = viewModel::goForward, enabled = activeTab.canGoForward) {
                    Icon(Icons.Default.ArrowForward, contentDescription = "Вперёд")
                }
                IconButton(onClick = viewModel::reload) {
                    Icon(Icons.Default.Refresh, contentDescription = "Обновить")
                }
                IconButton(onClick = viewModel::goHome) {
                    Icon(Icons.Default.Home, contentDescription = "Главная")
                }
                OutlinedTextField(
                    value = address,
                    onValueChange = { address = it },
                    modifier = Modifier.weight(1f),
                    singleLine = true,
                    label = { Text("Адрес или поиск") }
                )
                IconButton(onClick = { viewModel.navigateFromAddress(address) }) {
                    Icon(Icons.Default.ArrowForward, contentDescription = "Перейти")
                }
                IconButton(onClick = { bookmarksVisible = true }) {
                    Icon(Icons.Default.Bookmark, contentDescription = "Закладки")
                }
            }

            if (activeTab.isLoading) {
                LinearProgressIndicator(
                    progress = activeTab.progress / 100f,
                    modifier = Modifier.fillMaxWidth()
                )
            }

            key(activeTab.id) {
                BrowserWebView(
                    tab = activeTab,
                    viewModel = viewModel,
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }

    if (bookmarksVisible) {
        BookmarksDialog(
            bookmarks = state.bookmarks,
            canSaveCurrent = activeTab.currentUrl != HOME_URL,
            onSaveCurrent = viewModel::addCurrentBookmark,
            onOpenBookmark = { bookmark ->
                viewModel.navigate(bookmark.url)
                bookmarksVisible = false
            },
            onClear = viewModel::clearBookmarks,
            onDismiss = { bookmarksVisible = false }
        )
    }
}

@Composable
private fun BrowserWebView(tab: BrowserTab, viewModel: BrowserViewModel, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val request = remember(tab.currentUrl, tab.requestVersion) { LoadRequest(tab.currentUrl, tab.requestVersion) }

    AndroidView(
        modifier = modifier.fillMaxSize(),
        factory = { viewContext -> createWebView(viewContext, tab.id, viewModel) },
        update = { webView -> applyLoadRequest(webView, request) }
    )
}

private data class LoadRequest(val url: String, val version: Long)

private fun applyLoadRequest(webView: WebView, wanted: LoadRequest) {
    val previous = webView.tag as? LoadRequest
    if (previous == wanted) return

    val currentUrl = webView.url.orEmpty()
    webView.tag = wanted
    when {
        previous == null -> webView.loadUrl(wanted.url)
        previous.url != wanted.url && currentUrl == wanted.url -> Unit
        previous.url == wanted.url -> webView.reload()
        else -> webView.loadUrl(wanted.url)
    }
}

private fun createWebView(context: Context, tabId: String, viewModel: BrowserViewModel): WebView {
    return WebView(context).apply {
        setBackgroundColor(Color.rgb(16, 19, 31))
        settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            databaseEnabled = true
            loadWithOverviewMode = true
            useWideViewPort = true
            setSupportZoom(true)
            builtInZoomControls = true
            displayZoomControls = false
            setSupportMultipleWindows(false)
            allowFileAccess = true
            allowContentAccess = false
            allowFileAccessFromFileURLs = false
            allowUniversalAccessFromFileURLs = false
            mediaPlaybackRequiresUserGesture = true
        }
        webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val uri = request.url
                return if (uri.scheme in setOf("http", "https", "file")) {
                    false
                } else {
                    runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, uri)) }
                    true
                }
            }

            override fun onPageStarted(view: WebView, url: String, favicon: android.graphics.Bitmap?) {
                viewModel.pageStarted(tabId)
            }

            override fun onPageFinished(view: WebView, url: String) {
                viewModel.pageFinished(tabId, url)
            }
        }
        webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView, newProgress: Int) {
                viewModel.pageProgress(tabId, newProgress)
            }

            override fun onReceivedTitle(view: WebView, title: String?) {
                title?.let { viewModel.updateTitle(tabId, it) }
            }
        }
        setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            val fileName = URLUtil.guessFileName(url, contentDisposition, mimeType)
            val request = DownloadManager.Request(Uri.parse(url)).apply {
                setTitle(fileName)
                setDescription("Скачивание через Veto Browser")
                setMimeType(mimeType)
                if (!userAgent.isNullOrBlank()) addRequestHeader("User-Agent", userAgent)
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, fileName)
            }
            val manager = context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
            manager.enqueue(request)
            Toast.makeText(context, "Файл сохраняется в Загрузки", Toast.LENGTH_SHORT).show()
        }
    }
}

@Composable
private fun BookmarksDialog(
    bookmarks: List<Bookmark>,
    canSaveCurrent: Boolean,
    onSaveCurrent: () -> Unit,
    onOpenBookmark: (Bookmark) -> Unit,
    onClear: () -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Закладки") },
        text = {
            Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                TextButton(onClick = onSaveCurrent, enabled = canSaveCurrent) {
                    Icon(Icons.Default.BookmarkAdd, contentDescription = null)
                    Spacer(Modifier.width(8.dp))
                    Text("Добавить текущую страницу")
                }
                Divider()
                if (bookmarks.isEmpty()) {
                    Text("Закладок пока нет", modifier = Modifier.padding(vertical = 16.dp))
                } else {
                    bookmarks.forEach { bookmark ->
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { onOpenBookmark(bookmark) }
                                .padding(vertical = 10.dp)
                        ) {
                            Text(bookmark.title, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text(
                                bookmark.url,
                                style = MaterialTheme.typography.bodySmall,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(onClick = onDismiss) { Text("Готово") }
        },
        dismissButton = {
            if (bookmarks.isNotEmpty()) {
                TextButton(onClick = onClear, colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error)) {
                    Icon(Icons.Default.Delete, contentDescription = null)
                    Spacer(Modifier.width(4.dp))
                    Text("Очистить")
                }
            }
        }
    )
}

private fun displayAddress(url: String): String = runCatching {
    Uri.parse(url).host ?: url
}.getOrDefault(url)

private val VetoDarkColors: ColorScheme = darkColorScheme(
    primary = ComposeColor(0xFFADB7FF),
    secondary = ComposeColor(0xFF9DCCFF),
    background = ComposeColor(0xFF10131F),
    surface = ComposeColor(0xFF202431),
    surfaceVariant = ComposeColor(0xFF30364A)
)

@Composable
private fun VetoBrowserTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = VetoDarkColors, content = content)
}
