package ru.vetobrowser

import javafx.application.Application
import javafx.application.Platform
import javafx.concurrent.Worker
import javafx.geometry.Insets
import javafx.geometry.Pos
import javafx.scene.Scene
import javafx.scene.control.Alert
import javafx.scene.control.Button
import javafx.scene.control.ButtonType
import javafx.scene.control.Label
import javafx.scene.control.Menu
import javafx.scene.control.MenuBar
import javafx.scene.control.MenuItem
import javafx.scene.control.ProgressBar
import javafx.scene.control.SeparatorMenuItem
import javafx.scene.control.Tab
import javafx.scene.control.TabPane
import javafx.scene.control.TextField
import javafx.scene.control.Tooltip
import javafx.scene.input.KeyCode
import javafx.scene.input.KeyCodeCombination
import javafx.scene.input.KeyCombination
import javafx.scene.input.KeyEvent
import javafx.scene.layout.BorderPane
import javafx.scene.layout.HBox
import javafx.scene.layout.Priority
import javafx.scene.layout.StackPane
import javafx.scene.layout.VBox
import javafx.scene.web.WebEngine
import javafx.scene.web.WebView
import javafx.stage.Stage
import javafx.util.Callback
import java.net.URI
import kotlin.math.roundToInt

fun main() {
    Application.launch(VetoBrowserApp::class.java)
}

private class VetoBrowserApp : Application() {
    private data class BrowserTab(
        val tab: Tab,
        val view: WebView,
        var showingHome: Boolean = false
    ) {
        val engine: WebEngine
            get() = view.engine
    }

    private val bookmarks = BookmarkStore()
    private val browsers = linkedMapOf<Tab, BrowserTab>()

    private lateinit var stage: Stage
    private lateinit var tabPane: TabPane
    private lateinit var addressField: TextField
    private lateinit var backButton: Button
    private lateinit var forwardButton: Button
    private lateinit var reloadButton: Button
    private lateinit var bookmarkButton: Button
    private lateinit var progressBar: ProgressBar
    private lateinit var statusLabel: Label
    private lateinit var zoomLabel: Label
    private lateinit var bookmarksMenu: Menu

    override fun start(primaryStage: Stage) {
        stage = primaryStage
        tabPane = TabPane().apply {
            tabClosingPolicy = TabPane.TabClosingPolicy.ALL_TABS
            selectionModel.selectedItemProperty().addListener { _, _, _ ->
                syncAddressBar()
                refreshNavigationState()
            }
        }

        val root = BorderPane().apply {
            top = VBox(createMenuBar(), createNavigationBar())
            center = tabPane
            bottom = createStatusBar()
        }

        val scene = Scene(root, 1280.0, 820.0)
        scene.stylesheets += javaClass.getResource("/app.css")!!.toExternalForm()
        installKeyboardShortcuts(scene)

        primaryStage.apply {
            title = APP_NAME
            minWidth = 900.0
            minHeight = 620.0
            this.scene = scene
            show()
        }

        createBrowserTab()
    }

    override fun stop() {
        bookmarks.flush()
    }

    private fun createMenuBar(): MenuBar {
        val fileMenu = Menu("Файл").apply {
            items += menuItem("Новая вкладка", KeyCode.T) { createBrowserTab() }
            items += menuItem("Закрыть вкладку", KeyCode.W) { closeCurrentTab() }
            items += SeparatorMenuItem()
            items += MenuItem("Выход").apply { setOnAction { Platform.exit() } }
        }

        val navigationMenu = Menu("Навигация").apply {
            items += MenuItem("Назад").apply { setOnAction { goBack() } }
            items += MenuItem("Вперёд").apply { setOnAction { goForward() } }
            items += MenuItem("Обновить").apply {
                accelerator = KeyCodeCombination(KeyCode.R, KeyCombination.CONTROL_DOWN)
                setOnAction { currentBrowser()?.engine?.reload() }
            }
            items += MenuItem("На главную").apply { setOnAction { currentBrowser()?.let(::loadHome) } }
        }

        bookmarksMenu = Menu("Закладки").apply {
            setOnShowing { populateBookmarksMenu() }
        }

        val viewMenu = Menu("Вид").apply {
            items += MenuItem("Увеличить масштаб").apply {
                accelerator = KeyCodeCombination(KeyCode.EQUALS, KeyCombination.CONTROL_DOWN)
                setOnAction { changeZoom(0.1) }
            }
            items += MenuItem("Уменьшить масштаб").apply {
                accelerator = KeyCodeCombination(KeyCode.MINUS, KeyCombination.CONTROL_DOWN)
                setOnAction { changeZoom(-0.1) }
            }
            items += MenuItem("Сбросить масштаб").apply {
                accelerator = KeyCodeCombination(KeyCode.DIGIT0, KeyCombination.CONTROL_DOWN)
                setOnAction { resetZoom() }
            }
        }

        val helpMenu = Menu("Справка").apply {
            items += MenuItem("О Veto Browser").apply { setOnAction { showAbout() } }
        }

        return MenuBar(fileMenu, navigationMenu, bookmarksMenu, viewMenu, helpMenu)
    }

    private fun createNavigationBar(): HBox {
        backButton = navigationButton("←", "Назад") { goBack() }
        forwardButton = navigationButton("→", "Вперёд") { goForward() }
        reloadButton = navigationButton("↻", "Обновить") { currentBrowser()?.engine?.reload() }
        val homeButton = navigationButton("⌂", "Главная") { currentBrowser()?.let(::loadHome) }

        addressField = TextField().apply {
            styleClass += "address-field"
            promptText = "Введите адрес сайта или поисковый запрос"
            setOnAction { openAddress() }
        }
        HBox.setHgrow(addressField, Priority.ALWAYS)

        bookmarkButton = navigationButton("☆", "Добавить в закладки") { saveCurrentPage() }.apply {
            styleClass += "bookmark-button"
        }
        val newTabButton = navigationButton("+", "Новая вкладка") { createBrowserTab() }

        return HBox(7.0, backButton, forwardButton, reloadButton, homeButton, addressField, bookmarkButton, newTabButton).apply {
            alignment = Pos.CENTER_LEFT
            padding = Insets(8.0, 12.0, 9.0, 12.0)
            styleClass += "navigation-bar"
        }
    }

    private fun createStatusBar(): HBox {
        statusLabel = Label("Готово").apply {
            styleClass += "status-label"
            maxWidth = Double.MAX_VALUE
        }
        HBox.setHgrow(statusLabel, Priority.ALWAYS)

        progressBar = ProgressBar(0.0).apply {
            prefWidth = 130.0
            isVisible = false
            isManaged = false
        }
        zoomLabel = Label("100%").apply { styleClass += "zoom-label" }

        return HBox(12.0, statusLabel, progressBar, zoomLabel).apply {
            alignment = Pos.CENTER_LEFT
            padding = Insets(5.0, 13.0, 6.0, 13.0)
            styleClass += "status-bar"
        }
    }

    private fun navigationButton(text: String, tip: String, action: () -> Unit): Button =
        Button(text).apply {
            styleClass += "navigation-button"
            tooltip = Tooltip(tip)
            setOnAction { action() }
            isFocusTraversable = false
        }

    private fun menuItem(text: String, keyCode: KeyCode, action: () -> Unit): MenuItem =
        MenuItem(text).apply {
            accelerator = KeyCodeCombination(keyCode, KeyCombination.CONTROL_DOWN)
            setOnAction { action() }
        }

    private fun createBrowserTab(initialAddress: String? = null, select: Boolean = true): BrowserTab {
        val tab = Tab("Новая вкладка")
        val browser = BrowserTab(tab, WebView().apply {
            isContextMenuEnabled = true
        })
        tab.content = StackPane(browser.view)
        tab.setOnClosed {
            browsers.remove(tab)
            if (tabPane.tabs.isEmpty()) {
                Platform.runLater { createBrowserTab() }
            }
        }
        browsers[tab] = browser
        tabPane.tabs += tab
        if (select) tabPane.selectionModel.select(tab)

        configureBrowser(browser)
        if (initialAddress == null) loadHome(browser) else navigate(browser, initialAddress)
        return browser
    }

    private fun configureBrowser(browser: BrowserTab) {
        val engine = browser.engine
        engine.createPopupHandler = Callback {
            createBrowserTab(initialAddress = null, select = true).engine
        }
        engine.setOnAlert { event ->
            if (currentBrowser() === browser) statusLabel.text = event.data.take(150)
        }
        engine.setOnStatusChanged { event ->
            if (currentBrowser() === browser && event.data.isNotBlank()) statusLabel.text = event.data
        }
        engine.titleProperty().addListener { _, _, _ ->
            updateTabTitle(browser)
        }
        engine.locationProperty().addListener { _, _, location ->
            if (browser.showingHome && !location.equals("about:blank", ignoreCase = true)) {
                browser.showingHome = false
            }
            if (currentBrowser() === browser) {
                syncAddressBar()
                refreshNavigationState()
            }
            updateTabTitle(browser)
        }
        engine.history.currentIndexProperty().addListener { _, _, _ ->
            if (currentBrowser() === browser) refreshNavigationState()
        }
        engine.loadWorker.progressProperty().addListener { _, _, progress ->
            if (currentBrowser() === browser) {
                progressBar.progress = progress.toDouble().coerceIn(0.0, 1.0)
            }
        }
        engine.loadWorker.stateProperty().addListener { _, _, state ->
            if (currentBrowser() !== browser) return@addListener
            when (state) {
                Worker.State.SCHEDULED, Worker.State.RUNNING -> {
                    progressBar.isVisible = true
                    progressBar.isManaged = true
                    statusLabel.text = "Загрузка…"
                }

                Worker.State.SUCCEEDED -> {
                    progressBar.isVisible = false
                    progressBar.isManaged = false
                    statusLabel.text = if (browser.showingHome) "Главная страница" else "Готово"
                }

                Worker.State.FAILED -> {
                    progressBar.isVisible = false
                    progressBar.isManaged = false
                    statusLabel.text = "Не удалось открыть страницу"
                }

                Worker.State.CANCELLED -> {
                    progressBar.isVisible = false
                    progressBar.isManaged = false
                    statusLabel.text = "Загрузка отменена"
                }

                Worker.State.READY -> Unit
            }
            refreshNavigationState()
            updateTabTitle(browser)
        }
    }

    private fun currentBrowser(): BrowserTab? =
        tabPane.selectionModel.selectedItem?.let { browsers[it] }

    private fun openAddress() {
        val value = addressField.text
        if (value.equals("about:home", ignoreCase = true)) {
            currentBrowser()?.let(::loadHome)
            return
        }
        val resolved = UrlResolver.resolve(value)
        if (resolved == null) return
        if (resolved.startsWith("about:")) {
            statusLabel.text = "Поддерживается только about:home"
            return
        }
        currentBrowser()?.let { navigate(it, resolved) }
    }

    private fun navigate(browser: BrowserTab, address: String) {
        browser.showingHome = false
        browser.engine.load(address)
        if (currentBrowser() === browser) {
            addressField.text = address
            addressField.positionCaret(address.length)
        }
    }

    private fun loadHome(browser: BrowserTab) {
        browser.showingHome = true
        browser.engine.loadContent(HomePage.content(bookmarks.all()), "text/html")
        if (currentBrowser() === browser) {
            addressField.text = "about:home"
            statusLabel.text = "Главная страница"
            refreshNavigationState()
        }
    }

    private fun goBack() {
        currentBrowser()?.let { browser ->
            if (browser.engine.history.currentIndex > 0) browser.engine.history.go(-1)
        }
    }

    private fun goForward() {
        currentBrowser()?.let { browser ->
            val history = browser.engine.history
            if (history.currentIndex < history.entries.size - 1) history.go(1)
        }
    }

    private fun closeCurrentTab() {
        currentBrowser()?.tab?.let { tabPane.tabs.remove(it) }
    }

    private fun saveCurrentPage() {
        val browser = currentBrowser() ?: return
        if (browser.showingHome || browser.engine.location.isBlank()) {
            statusLabel.text = "Главную страницу сохранять не нужно"
            return
        }
        val title = browser.engine.title?.trim().orEmpty().ifBlank { displayAddress(browser.engine.location) }
        bookmarks.add(title, browser.engine.location)
        statusLabel.text = "Добавлено в закладки"
    }

    private fun populateBookmarksMenu() {
        bookmarksMenu.items.clear()
        bookmarksMenu.items += MenuItem("Добавить текущую страницу").apply { setOnAction { saveCurrentPage() } }
        bookmarksMenu.items += SeparatorMenuItem()

        val savedBookmarks = bookmarks.all()
        if (savedBookmarks.isEmpty()) {
            bookmarksMenu.items += MenuItem("Закладок пока нет").apply { isDisable = true }
        } else {
            savedBookmarks.forEach { bookmark ->
                bookmarksMenu.items += MenuItem(bookmark.title).apply {
                    setOnAction { currentBrowser()?.let { navigate(it, bookmark.url) } }
                }
            }
            bookmarksMenu.items += SeparatorMenuItem()
            bookmarksMenu.items += MenuItem("Очистить все закладки").apply {
                setOnAction { clearBookmarks() }
            }
        }
    }

    private fun clearBookmarks() {
        val choice = Alert(
            Alert.AlertType.CONFIRMATION,
            "Удалить все сохранённые закладки? Это действие нельзя отменить.",
            ButtonType.OK,
            ButtonType.CANCEL
        ).apply {
            title = APP_NAME
            headerText = "Очистить закладки"
            initOwner(stage)
        }.showAndWait()
        if (choice.orElse(ButtonType.CANCEL) == ButtonType.OK) {
            bookmarks.clear()
            statusLabel.text = "Закладки удалены"
        }
    }

    private fun changeZoom(delta: Double) {
        currentBrowser()?.let { browser ->
            browser.view.zoom = (browser.view.zoom + delta).coerceIn(0.5, 2.5)
            updateZoomLabel(browser)
        }
    }

    private fun resetZoom() {
        currentBrowser()?.let { browser ->
            browser.view.zoom = 1.0
            updateZoomLabel(browser)
        }
    }

    private fun syncAddressBar() {
        val browser = currentBrowser() ?: return
        addressField.text = if (browser.showingHome) "about:home" else browser.engine.location
        updateZoomLabel(browser)
        updateStageTitle(browser)
    }

    private fun refreshNavigationState() {
        val browser = currentBrowser()
        val history = browser?.engine?.history
        backButton.isDisable = browser == null || history == null || history.currentIndex <= 0
        forwardButton.isDisable = browser == null || history == null || history.currentIndex >= history.entries.size - 1
        reloadButton.isDisable = browser == null || browser.showingHome
        bookmarkButton.isDisable = browser == null || browser.showingHome
    }

    private fun updateTabTitle(browser: BrowserTab) {
        val title = when {
            browser.showingHome -> "Новая вкладка"
            !browser.engine.title.isNullOrBlank() -> browser.engine.title.trim()
            else -> displayAddress(browser.engine.location)
        }
        browser.tab.text = shorten(title, 30)
        if (currentBrowser() === browser) updateStageTitle(browser)
    }

    private fun updateStageTitle(browser: BrowserTab) {
        val pageTitle = browser.tab.text.takeIf { it.isNotBlank() } ?: APP_NAME
        stage.title = "$pageTitle — $APP_NAME"
    }

    private fun updateZoomLabel(browser: BrowserTab) {
        zoomLabel.text = "${(browser.view.zoom * 100).roundToInt()}%"
    }

    private fun displayAddress(location: String): String = runCatching {
        URI(location).host ?: location
    }.getOrDefault(location).ifBlank { "Новая вкладка" }

    private fun shorten(value: String, maxLength: Int): String =
        if (value.length <= maxLength) value else value.take(maxLength - 1) + "…"

    private fun showAbout() {
        Alert(Alert.AlertType.INFORMATION).apply {
            title = "О программе"
            headerText = APP_NAME
            contentText = "Настольный браузер на Kotlin и JavaFX WebView.\n\n" +
                "Ctrl+L — адресная строка\n" +
                "Ctrl+T — новая вкладка\n" +
                "Ctrl+W — закрыть вкладку"
            initOwner(stage)
            showAndWait()
        }
    }

    private fun installKeyboardShortcuts(scene: Scene) {
        scene.addEventFilter(KeyEvent.KEY_PRESSED) { event ->
            when {
                event.isControlDown && event.code == KeyCode.L -> {
                    addressField.requestFocus()
                    addressField.selectAll()
                    event.consume()
                }

                event.isControlDown && event.code == KeyCode.T -> {
                    createBrowserTab()
                    event.consume()
                }

                event.isControlDown && event.code == KeyCode.W -> {
                    closeCurrentTab()
                    event.consume()
                }

                event.isControlDown && event.code == KeyCode.R -> {
                    currentBrowser()?.engine?.reload()
                    event.consume()
                }

                event.isControlDown && (event.code == KeyCode.EQUALS || event.code == KeyCode.ADD) -> {
                    changeZoom(0.1)
                    event.consume()
                }

                event.isControlDown && (event.code == KeyCode.MINUS || event.code == KeyCode.SUBTRACT) -> {
                    changeZoom(-0.1)
                    event.consume()
                }

                event.isControlDown && event.code == KeyCode.DIGIT0 -> {
                    resetZoom()
                    event.consume()
                }

                event.isAltDown && event.code == KeyCode.LEFT -> {
                    goBack()
                    event.consume()
                }

                event.isAltDown && event.code == KeyCode.RIGHT -> {
                    goForward()
                    event.consume()
                }
            }
        }
    }

    private companion object {
        const val APP_NAME = "Veto Browser"
    }
}
