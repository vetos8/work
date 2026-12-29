package ru.vetobook.reader

import android.app.Application
import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoStories
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material.icons.filled.ChevronLeft
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.FormatSize
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.MenuBook
import androidx.compose.material.icons.filled.MoreHoriz
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.Divider
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.AndroidViewModel
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

private const val PREFS_NAME = "veto_book_reader"
private const val LAST_PAGE_KEY = "last_page"
private const val FONT_SIZE_KEY = "font_size"
private const val THEME_KEY = "theme"
private const val BOOKMARKS_KEY = "bookmarked_pages"

class MainActivity : ComponentActivity() {
    private val readerViewModel: ReaderViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            VetoBookTheme(readerViewModel.uiState.theme) {
                BookReader(readerViewModel)
            }
        }
    }
}

enum class PageKind { COVER, CHAPTER, TEXT }

enum class ReaderTheme(val label: String) {
    LIGHT("Светлая"),
    SEPIA("Сепия"),
    NIGHT("Ночная")
}

data class BookPage(
    val kind: PageKind,
    val chapter: String = "",
    val title: String = "",
    val body: String = ""
)

data class ReaderUiState(
    val theme: ReaderTheme,
    val fontSize: Float,
    val lastPage: Int,
    val bookmarks: Set<Int>
)

class ReaderViewModel(application: Application) : AndroidViewModel(application) {
    private val preferences = application.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    var uiState by mutableStateOf(
        ReaderUiState(
            theme = ReaderTheme.entries.getOrElse(preferences.getInt(THEME_KEY, 0)) { ReaderTheme.LIGHT },
            fontSize = preferences.getFloat(FONT_SIZE_KEY, 19f).coerceIn(15f, 28f),
            lastPage = preferences.getInt(LAST_PAGE_KEY, 0).coerceIn(0, Book.pages.lastIndex),
            bookmarks = preferences.getStringSet(BOOKMARKS_KEY, emptySet())
                .orEmpty()
                .mapNotNull { it.toIntOrNull() }
                .filter { it in Book.pages.indices }
                .toSet()
        )
    )
        private set

    fun setCurrentPage(page: Int) {
        if (page !in Book.pages.indices || page == uiState.lastPage) return
        uiState = uiState.copy(lastPage = page)
        preferences.edit().putInt(LAST_PAGE_KEY, page).apply()
    }

    fun setFontSize(size: Float) {
        val validatedSize = size.coerceIn(15f, 28f)
        uiState = uiState.copy(fontSize = validatedSize)
        preferences.edit().putFloat(FONT_SIZE_KEY, validatedSize).apply()
    }

    fun setTheme(theme: ReaderTheme) {
        uiState = uiState.copy(theme = theme)
        preferences.edit().putInt(THEME_KEY, theme.ordinal).apply()
    }

    fun toggleBookmark(page: Int) {
        if (page !in Book.pages.indices) return
        val next = if (page in uiState.bookmarks) uiState.bookmarks - page else uiState.bookmarks + page
        uiState = uiState.copy(bookmarks = next)
        preferences.edit().putStringSet(BOOKMARKS_KEY, next.map(Int::toString).toSet()).apply()
    }
}

@Composable
private fun BookReader(viewModel: ReaderViewModel) {
    val state = viewModel.uiState
    val pagerState = rememberPagerState(
        initialPage = state.lastPage,
        pageCount = { Book.pages.size }
    )
    val scope = rememberCoroutineScope()
    var showContents by remember { mutableStateOf(false) }
    var showSettings by remember { mutableStateOf(false) }

    LaunchedEffect(pagerState) {
        snapshotFlow { pagerState.currentPage }.collectLatest(viewModel::setCurrentPage)
    }

    BackHandler(enabled = pagerState.currentPage > 0) {
        scope.launch { pagerState.animateScrollToPage(pagerState.currentPage - 1) }
    }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            ReaderTopBar(
                page = pagerState.currentPage,
                bookmarked = pagerState.currentPage in state.bookmarks,
                onOpenContents = { showContents = true },
                onOpenSettings = { showSettings = true },
                onToggleBookmark = { viewModel.toggleBookmark(pagerState.currentPage) }
            )

            HorizontalPager(
                state = pagerState,
                modifier = Modifier.weight(1f),
                contentPadding = PaddingValues(horizontal = 12.dp),
                pageSpacing = 10.dp,
                key = { Book.pages[it].title + it },
                userScrollEnabled = true,
                beyondViewportPageCount = 1
            ) { pageNumber ->
                val pageOffset = (pagerState.currentPage - pageNumber) + pagerState.currentPageOffsetFraction
                ReaderPage(
                    page = Book.pages[pageNumber],
                    pageNumber = pageNumber,
                    fontSize = state.fontSize,
                    modifier = Modifier
                        .fillMaxHeight()
                        .graphicsLayer {
                            rotationY = pageOffset * -9f
                            transformOrigin = TransformOrigin(
                                pivotFractionX = if (pageOffset < 0f) 0f else 1f,
                                pivotFractionY = 0.5f
                            )
                        }
                        .alpha((1f - kotlin.math.abs(pageOffset) * 0.32f).coerceIn(0.68f, 1f))
                )
            }

            ReaderFooter(
                page = pagerState.currentPage,
                count = Book.pages.size,
                canGoBack = pagerState.currentPage > 0,
                canGoForward = pagerState.currentPage < Book.pages.lastIndex,
                onPrevious = { scope.launch { pagerState.animateScrollToPage(pagerState.currentPage - 1) } },
                onNext = { scope.launch { pagerState.animateScrollToPage(pagerState.currentPage + 1) } }
            )
        }
    }

    if (showContents) {
        ContentsDialog(
            currentPage = pagerState.currentPage,
            bookmarks = state.bookmarks,
            onPageSelected = { page ->
                showContents = false
                scope.launch { pagerState.animateScrollToPage(page) }
            },
            onDismiss = { showContents = false }
        )
    }

    if (showSettings) {
        SettingsDialog(
            currentSize = state.fontSize,
            currentTheme = state.theme,
            onFontSizeChange = viewModel::setFontSize,
            onThemeChange = viewModel::setTheme,
            onDismiss = { showSettings = false }
        )
    }
}

@Composable
private fun ReaderTopBar(
    page: Int,
    bookmarked: Boolean,
    onOpenContents: () -> Unit,
    onOpenSettings: () -> Unit,
    onToggleBookmark: () -> Unit
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .height(62.dp)
            .padding(horizontal = 6.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        IconButton(onClick = onOpenContents) {
            Icon(Icons.Default.List, contentDescription = "Оглавление")
        }
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = if (page == 0) Book.title else Book.pages[page].chapter.ifBlank { Book.title },
                style = MaterialTheme.typography.titleSmall,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = Book.author,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1
            )
        }
        IconButton(onClick = onToggleBookmark) {
            Icon(
                imageVector = if (bookmarked) Icons.Default.Bookmark else Icons.Default.BookmarkBorder,
                contentDescription = if (bookmarked) "Удалить закладку" else "Поставить закладку",
                tint = if (bookmarked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
            )
        }
        IconButton(onClick = onOpenSettings) {
            Icon(Icons.Default.FormatSize, contentDescription = "Настройки чтения")
        }
    }
    Divider(color = MaterialTheme.colorScheme.outlineVariant)
}

@Composable
private fun ReaderPage(page: BookPage, pageNumber: Int, fontSize: Float, modifier: Modifier = Modifier) {
    val palette = MaterialTheme.colorScheme
    Card(
        modifier = modifier.padding(vertical = 8.dp),
        shape = RoundedCornerShape(10.dp),
        colors = CardDefaults.cardColors(containerColor = palette.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        when (page.kind) {
            PageKind.COVER -> BookCover(page, modifier = Modifier.fillMaxSize())
            PageKind.CHAPTER -> ChapterPage(page, pageNumber, modifier = Modifier.fillMaxSize())
            PageKind.TEXT -> TextPage(page, fontSize, pageNumber, modifier = Modifier.fillMaxSize())
        }
    }
}

@Composable
private fun BookCover(page: BookPage, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .padding(horizontal = 32.dp)
            .wrapContentHeight(Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Icon(
            imageVector = Icons.Default.AutoStories,
            contentDescription = null,
            modifier = Modifier.size(64.dp),
            tint = MaterialTheme.colorScheme.primary
        )
        Spacer(Modifier.height(26.dp))
        Text(
            page.title, style = MaterialTheme.typography.displaySmall, textAlign = TextAlign.Center)
        Spacer(Modifier.height(12.dp))
        Text(
            Book.author,
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.primary,
            textAlign = TextAlign.Center
        )
        Spacer(Modifier.height(36.dp))
        Text(
            page.body,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            lineHeight = 23.sp
        )
        Spacer(Modifier.height(34.dp))
        Text(
            "Листайте страницы пальцем",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun ChapterPage(page: BookPage, pageNumber: Int, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier
            .padding(32.dp)
            .wrapContentHeight(Alignment.CenterVertically),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text(
            "ГЛАВА ${Book.chapterNumber(pageNumber)}",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.primary,
            letterSpacing = 2.sp
        )
        Spacer(Modifier.height(18.dp))
        Text(page.title, style = MaterialTheme.typography.headlineMedium, textAlign = TextAlign.Center)
        Spacer(Modifier.height(24.dp))
        Text(
            page.body,
            style = MaterialTheme.typography.bodyLarge,
            fontStyle = FontStyle.Italic,
            textAlign = TextAlign.Center,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            lineHeight = 27.sp
        )
    }
}

@Composable
private fun TextPage(page: BookPage, fontSize: Float, pageNumber: Int, modifier: Modifier = Modifier) {
    val scrollState = rememberScrollState()
    Column(
        modifier = modifier
            .verticalScroll(scrollState)
            .padding(horizontal = 23.dp, vertical = 27.dp)
    ) {
        Text(
            page.chapter,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.primary
        )
        Spacer(Modifier.height(12.dp))
        if (page.title.isNotBlank()) {
            Text(page.title, style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(18.dp))
        }
        Text(
            page.body,
            fontFamily = FontFamily.Serif,
            fontSize = fontSize.sp,
            lineHeight = (fontSize * 1.58f).sp,
            color = MaterialTheme.colorScheme.onSurface
        )
        Spacer(Modifier.height(26.dp))
        Text(
            text = "— $pageNumber —",
            modifier = Modifier.fillMaxWidth(),
            textAlign = TextAlign.Center,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun ReaderFooter(
    page: Int,
    count: Int,
    canGoBack: Boolean,
    canGoForward: Boolean,
    onPrevious: () -> Unit,
    onNext: () -> Unit
) {
    Column(modifier = Modifier.fillMaxWidth()) {
        LinearProgressIndicator(
            progress = (page + 1).toFloat() / count.toFloat(),
            modifier = Modifier.fillMaxWidth(),
            color = MaterialTheme.colorScheme.primary,
            trackColor = MaterialTheme.colorScheme.surfaceVariant
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .height(54.dp)
                .padding(horizontal = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            IconButton(onClick = onPrevious, enabled = canGoBack) {
                Icon(Icons.Default.ChevronLeft, contentDescription = "Предыдущая страница")
            }
            Text(
                text = "${page + 1} / $count",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            IconButton(onClick = onNext, enabled = canGoForward) {
                Icon(Icons.Default.ChevronRight, contentDescription = "Следующая страница")
            }
        }
    }
}

@Composable
private fun ContentsDialog(
    currentPage: Int,
    bookmarks: Set<Int>,
    onPageSelected: (Int) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Оглавление") },
        text = {
            Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                Book.chapterPages.forEach { page ->
                    val bookPage = Book.pages[page]
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onPageSelected(page) }
                            .padding(vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Icon(
                            imageVector = if (page == currentPage) Icons.Default.MenuBook else Icons.Default.MoreHoriz,
                            contentDescription = null,
                            tint = if (page == currentPage) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Spacer(Modifier.width(12.dp))
                        Column(modifier = Modifier.weight(1f)) {
                            Text(bookPage.title, style = MaterialTheme.typography.bodyLarge)
                            Text(
                                "Страница ${page + 1}",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        if (page in bookmarks) {
                            Icon(Icons.Default.Bookmark, contentDescription = "Есть закладка", tint = MaterialTheme.colorScheme.primary)
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Закрыть") } }
    )
}

@Composable
private fun SettingsDialog(
    currentSize: Float,
    currentTheme: ReaderTheme,
    onFontSizeChange: (Float) -> Unit,
    onThemeChange: (ReaderTheme) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Настройки чтения") },
        text = {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.FormatSize, contentDescription = null)
                    Spacer(Modifier.width(10.dp))
                    Text("Размер текста: ${currentSize.toInt()} sp")
                }
                Slider(
                    value = currentSize,
                    onValueChange = onFontSizeChange,
                    valueRange = 15f..28f,
                    steps = 12
                )
                Spacer(Modifier.height(14.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Default.DarkMode, contentDescription = null)
                    Spacer(Modifier.width(10.dp))
                    Text("Оформление")
                }
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    ReaderTheme.entries.forEach { theme ->
                        FilterChip(
                            selected = currentTheme == theme,
                            onClick = { onThemeChange(theme) },
                            label = { Text(theme.label) }
                        )
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Готово") } }
    )
}

private object Book {
    const val title = "Маяк на краю лета"
    const val author = "Вето Бук · оригинальная история"

    val pages = listOf(
        BookPage(
            kind = PageKind.COVER,
            title = title,
            body = "Небольшая история о дороге, море и свете, который всегда виден тому, кто продолжает идти."
        ),
        BookPage(
            kind = PageKind.CHAPTER,
            title = "Тропинка к морю",
            body = "Иногда самое важное путешествие начинается там, где кончается привычная дорога."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Тропинка к морю",
            body = "В маленьком городе у самого моря утро всегда начиналось с ветра. Он проходил по узким улицам, шевелил ставни и приносил запах соли так рано, что люди ещё не успевали вспомнить свои заботы.\n\nЛиза любила слушать этот ветер на крыльце старого дома. Внизу, за крышами, блестела вода, а далеко на мысе едва различался белый маяк. Днём он казался игрушечным, но ночью его свет находил окно Лизы и медленно скользил по потолку."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Тропинка к морю",
            body = "В то утро письмо лежало в почтовом ящике между рекламой и газетой. На конверте не было обратного адреса, только нарисованный синими чернилами маяк. Внутри нашлась короткая записка: «Свет погас. Если можешь — приходи до заката».\n\nЛиза перечитала слова несколько раз, надела лёгкую куртку и положила письмо в карман. Тропинка к мысу была знакома ей с детства, но сегодня каждый поворот казался новым."
        ),
        BookPage(
            kind = PageKind.CHAPTER,
            title = "Комната смотрителя",
            body = "У маяка всё было тихо, будто море задержало дыхание и ждало решения."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Комната смотрителя",
            body = "Дверь оказалась незапертой. Внутри пахло деревом, машинным маслом и дождём, хотя небо было чистым. На столе стояла чашка с остывшим чаем, а рядом — тетрадь в выцветшей обложке.\n\n«Свет не исчезает сам», — прочла Лиза на первой странице. — «Он ждёт, пока кто-нибудь поднимется к нему». Внизу была нарисована стрелка, ведущая к винтовой лестнице."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Комната смотрителя",
            body = "Лестница уходила наверх так высоко, что её конец растворялся в полумраке. Сначала Лиза считала ступени, потом перестала. На середине пути она услышала, как ветер ударил в стекло, и вдруг испугалась: а что, если записку написал не человек?\n\nНо именно тогда в кармане шуршало письмо. Лиза вспомнила окно своей комнаты и ночной луч, который всегда возвращался. Она пошла дальше."
        ),
        BookPage(
            kind = PageKind.CHAPTER,
            title = "Свет, который возвращается",
            body = "На вершине можно увидеть не только море. Иногда оттуда видно собственную смелость."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Свет, который возвращается",
            body = "В фонарной комнате было светло от дня, но большая линза оставалась неподвижной. Рядом лежал старый рычаг, покрытый пылью. Лиза потянула его раз, потом второй. Ничего не произошло.\n\nТогда она вспомнила слова из тетради: свет ждёт, пока к нему поднимутся. Лиза положила ладонь на холодное стекло и тихо сказала: «Я здесь». В этот миг механизм дрогнул, где-то глубоко загудели шестерёнки, и линза начала медленно поворачиваться."
        ),
        BookPage(
            kind = PageKind.TEXT,
            chapter = "Свет, который возвращается",
            body = "Первый луч вспыхнул ещё до заката. Он прошёл над водой, над городом, над крышей старого дома и, наверное, уже искал её окно. Море ответило серебряной дорожкой.\n\nНа столе внизу Лиза оставила новую записку: «Свет работает. Завтра приду снова». Подпись она не поставила. Ей казалось, что маяк и так знает, кто был рядом."
        ),
        BookPage(
            kind = PageKind.CHAPTER,
            title = "Послесловие",
            body = "У каждой дороги есть свой маяк. Главное — не отворачиваться от света."
        )
    )

    val chapterPages: List<Int> = pages.indices.filter { pages[it].kind == PageKind.CHAPTER }

    fun chapterNumber(pageIndex: Int): Int = chapterPages.indexOf(pageIndex) + 1
}

private val LightScheme = lightColorScheme(
    primary = Color(0xFF285E88),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD1E8FF),
    onPrimaryContainer = Color(0xFF001D32),
    secondary = Color(0xFF536675),
    tertiary = Color(0xFF755B8D),
    background = Color(0xFFF8F5EF),
    onBackground = Color(0xFF1B1C1E),
    surface = Color(0xFFFFFBFF),
    onSurface = Color(0xFF1B1C1E),
    surfaceVariant = Color(0xFFDEE3EA),
    onSurfaceVariant = Color(0xFF42474D),
    outline = Color(0xFF72777E),
    outlineVariant = Color(0xFFC2C7CE)
)

private val SepiaScheme = lightColorScheme(
    primary = Color(0xFF835C22),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFFCDDA5),
    onPrimaryContainer = Color(0xFF2B1C00),
    secondary = Color(0xFF725B38),
    tertiary = Color(0xFF725B38),
    background = Color(0xFFF4E7D0),
    onBackground = Color(0xFF2A2115),
    surface = Color(0xFFFFF8E9),
    onSurface = Color(0xFF2A2115),
    surfaceVariant = Color(0xFFE7D7BB),
    onSurfaceVariant = Color(0xFF514534),
    outline = Color(0xFF7F725D),
    outlineVariant = Color(0xFFD1C4AA)
)

private val NightScheme = darkColorScheme(
    primary = Color(0xFFAACBFF),
    onPrimary = Color(0xFF003257),
    primaryContainer = Color(0xFF124875),
    onPrimaryContainer = Color(0xFFD5E3FF),
    secondary = Color(0xFFBBC8DC),
    tertiary = Color(0xFFE1B9FA),
    background = Color(0xFF101419),
    onBackground = Color(0xFFE0E2E8),
    surface = Color(0xFF1C2026),
    onSurface = Color(0xFFE0E2E8),
    surfaceVariant = Color(0xFF40474F),
    onSurfaceVariant = Color(0xFFC1C7D0),
    outline = Color(0xFF8B929A),
    outlineVariant = Color(0xFF40474F)
)

@Composable
private fun VetoBookTheme(theme: ReaderTheme, content: @Composable () -> Unit) {
    val colors = when (theme) {
        ReaderTheme.LIGHT -> LightScheme
        ReaderTheme.SEPIA -> SepiaScheme
        ReaderTheme.NIGHT -> NightScheme
    }
    MaterialTheme(colorScheme = colors, content = content)
}
