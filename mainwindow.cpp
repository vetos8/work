#include "mainwindow.h"

#include <QAction>
#include <QApplication>
#include <QDialog>
#include <QDir>
#include <QFileDialog>
#include <QFileInfo>
#include <QKeySequence>
#include <QLabel>
#include <QLineEdit>
#include <QMenu>
#include <QMenuBar>
#include <QMessageBox>
#include <QProgressBar>
#include <QRegularExpression>
#include <QSettings>
#include <QStandardPaths>
#include <QStatusBar>
#include <QStyle>
#include <QTabWidget>
#include <QToolBar>
#include <QUrlQuery>
#include <QVBoxLayout>
#include <QWebEngineDownloadRequest>
#include <QWebEngineHistory>
#include <QWebEngineNewWindowRequest>
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QWebEngineView>

namespace {
constexpr auto kBookmarksKey = "bookmarks";
constexpr auto kHomeAddress = "about:home";

QString displayAddress(const QUrl &url)
{
    if (!url.host().isEmpty()) {
        return url.host();
    }
    return url.toDisplayString();
}
} // namespace

MainWindow::MainWindow(QWidget *parent)
    : QMainWindow(parent)
{
    setWindowTitle(QStringLiteral("Veto Browser"));
    setMinimumSize(920, 620);
    resize(1280, 820);

    m_tabs = new QTabWidget(this);
    m_tabs->setDocumentMode(true);
    m_tabs->setTabsClosable(true);
    m_tabs->setMovable(true);
    setCentralWidget(m_tabs);

    setupActions();
    setupMenus();
    setupToolbar();
    setupDownloadHandling();

    connect(m_tabs, &QTabWidget::currentChanged, this, &MainWindow::updateForCurrentTab);
    connect(m_tabs, &QTabWidget::tabCloseRequested, this, [this](const int index) {
        auto *view = qobject_cast<QWebEngineView *>(m_tabs->widget(index));
        m_homeViews.remove(view);
        m_tabs->removeTab(index);
        if (view) {
            view->deleteLater();
        }
        if (m_tabs->count() == 0) {
            createTab();
        }
    });

    statusBar()->showMessage(QStringLiteral("Готово"));
    createTab();
}

void MainWindow::setupActions()
{
    m_backAction = new QAction(style()->standardIcon(QStyle::SP_ArrowBack), QStringLiteral("Назад"), this);
    m_backAction->setShortcut(QKeySequence::Back);
    connect(m_backAction, &QAction::triggered, this, [this] {
        if (auto *view = currentView()) {
            view->back();
        }
    });

    m_forwardAction = new QAction(style()->standardIcon(QStyle::SP_ArrowForward), QStringLiteral("Вперёд"), this);
    m_forwardAction->setShortcut(QKeySequence::Forward);
    connect(m_forwardAction, &QAction::triggered, this, [this] {
        if (auto *view = currentView()) {
            view->forward();
        }
    });

    m_reloadAction = new QAction(style()->standardIcon(QStyle::SP_BrowserReload), QStringLiteral("Обновить"), this);
    m_reloadAction->setShortcut(QKeySequence::Refresh);
    connect(m_reloadAction, &QAction::triggered, this, [this] {
        if (auto *view = currentView()) {
            view->reload();
        }
    });

    m_homeAction = new QAction(style()->standardIcon(QStyle::SP_DirHomeIcon), QStringLiteral("Главная"), this);
    connect(m_homeAction, &QAction::triggered, this, &MainWindow::goHome);

    auto *newTabAction = new QAction(QStringLiteral("Новая вкладка"), this);
    newTabAction->setShortcut(QKeySequence::AddTab);
    connect(newTabAction, &QAction::triggered, this, &MainWindow::createTab);

    auto *closeTabAction = new QAction(QStringLiteral("Закрыть вкладку"), this);
    closeTabAction->setShortcut(QKeySequence::Close);
    connect(closeTabAction, &QAction::triggered, this, &MainWindow::closeCurrentTab);

    m_addBookmarkAction = new QAction(QStringLiteral("Добавить в закладки"), this);
    connect(m_addBookmarkAction, &QAction::triggered, this, &MainWindow::saveCurrentBookmark);

    m_zoomInAction = new QAction(QStringLiteral("Увеличить масштаб"), this);
    m_zoomInAction->setShortcut(QKeySequence::ZoomIn);
    connect(m_zoomInAction, &QAction::triggered, this, &MainWindow::changeZoomIn);

    m_zoomOutAction = new QAction(QStringLiteral("Уменьшить масштаб"), this);
    m_zoomOutAction->setShortcut(QKeySequence::ZoomOut);
    connect(m_zoomOutAction, &QAction::triggered, this, &MainWindow::changeZoomOut);

    m_resetZoomAction = new QAction(QStringLiteral("Сбросить масштаб"), this);
    m_resetZoomAction->setShortcut(QKeySequence(Qt::CTRL | Qt::Key_0));
    connect(m_resetZoomAction, &QAction::triggered, this, &MainWindow::resetZoom);

    auto *focusAddressAction = new QAction(this);
    focusAddressAction->setShortcut(QKeySequence(Qt::CTRL | Qt::Key_L));
    addAction(focusAddressAction);
    connect(focusAddressAction, &QAction::triggered, this, [this] {
        m_address->setFocus();
        m_address->selectAll();
    });

    addAction(newTabAction);
    addAction(closeTabAction);
    addAction(m_reloadAction);
    addAction(m_zoomInAction);
    addAction(m_zoomOutAction);
    addAction(m_resetZoomAction);

    auto *fileMenu = menuBar()->addMenu(QStringLiteral("Файл"));
    fileMenu->addAction(newTabAction);
    fileMenu->addAction(closeTabAction);
    fileMenu->addSeparator();
    fileMenu->addAction(QStringLiteral("Выход"), qApp, &QApplication::quit, QKeySequence::Quit);

    auto *navigationMenu = menuBar()->addMenu(QStringLiteral("Навигация"));
    navigationMenu->addAction(m_backAction);
    navigationMenu->addAction(m_forwardAction);
    navigationMenu->addAction(m_reloadAction);
    navigationMenu->addAction(m_homeAction);

    m_bookmarksMenu = menuBar()->addMenu(QStringLiteral("Закладки"));
    connect(m_bookmarksMenu, &QMenu::aboutToShow, this, &MainWindow::populateBookmarksMenu);

    auto *viewMenu = menuBar()->addMenu(QStringLiteral("Вид"));
    viewMenu->addAction(m_zoomInAction);
    viewMenu->addAction(m_zoomOutAction);
    viewMenu->addAction(m_resetZoomAction);

    auto *helpMenu = menuBar()->addMenu(QStringLiteral("Справка"));
    helpMenu->addAction(QStringLiteral("О программе"), this, [this] {
        QMessageBox::about(this,
                           QStringLiteral("О Veto Browser"),
                           QStringLiteral("Veto Browser\n\n"
                                          "Браузер для ПК на C++ и Qt WebEngine.\n\n"
                                          "Ctrl+L — адресная строка\n"
                                          "Ctrl+T — новая вкладка\n"
                                          "Ctrl+W — закрыть вкладку"));
    });
}

void MainWindow::setupMenus()
{
    // Menus are created with the actions so keyboard shortcuts work from every tab.
}

void MainWindow::setupToolbar()
{
    auto *toolbar = addToolBar(QStringLiteral("Навигация"));
    toolbar->setMovable(false);
    toolbar->setToolButtonStyle(Qt::ToolButtonIconOnly);
    toolbar->addAction(m_backAction);
    toolbar->addAction(m_forwardAction);
    toolbar->addAction(m_reloadAction);
    toolbar->addAction(m_homeAction);

    m_address = new QLineEdit(toolbar);
    m_address->setPlaceholderText(QStringLiteral("Введите адрес сайта или поисковый запрос"));
    m_address->setClearButtonEnabled(true);
    m_address->setMinimumWidth(420);
    m_address->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Preferred);
    connect(m_address, &QLineEdit::returnPressed, this, &MainWindow::openAddress);
    toolbar->addWidget(m_address);

    toolbar->addAction(m_addBookmarkAction);
    auto *newTabAction = toolbar->addAction(QStringLiteral("+"));
    newTabAction->setToolTip(QStringLiteral("Новая вкладка"));
    connect(newTabAction, &QAction::triggered, this, &MainWindow::createTab);

    m_progress = new QProgressBar(this);
    m_progress->setMaximumWidth(150);
    m_progress->setTextVisible(false);
    m_progress->setVisible(false);
    statusBar()->addPermanentWidget(m_progress);
}

void MainWindow::setupDownloadHandling()
{
    auto *profile = QWebEngineProfile::defaultProfile();
    connect(profile, &QWebEngineProfile::downloadRequested, this, [this](QWebEngineDownloadRequest *download) {
        const auto downloads = QStandardPaths::writableLocation(QStandardPaths::DownloadLocation);
        const auto suggested = QDir(downloads).filePath(download->downloadFileName());
        const auto destination = QFileDialog::getSaveFileName(this,
                                                              QStringLiteral("Сохранить файл"),
                                                              suggested);
        if (destination.isEmpty()) {
            download->cancel();
            return;
        }

        const QFileInfo destinationInfo(destination);
        download->setDownloadDirectory(destinationInfo.absolutePath());
        download->setDownloadFileName(destinationInfo.fileName());
        download->accept();
        statusBar()->showMessage(QStringLiteral("Скачивание началось: %1").arg(destinationInfo.fileName()), 4000);
    });
}

void MainWindow::createTab()
{
    addTab();
}

QWebEngineView *MainWindow::addTab(const QUrl &url, const bool select)
{
    auto *view = new QWebEngineView(m_tabs);
    const auto index = m_tabs->addTab(view, QStringLiteral("Новая вкладка"));
    if (select) {
        m_tabs->setCurrentIndex(index);
    }

    connectView(view);
    if (url.isValid() && !url.isEmpty()) {
        navigate(view, url);
    } else {
        openHome(view);
    }
    return view;
}

void MainWindow::connectView(QWebEngineView *view)
{
    connect(view, &QWebEngineView::titleChanged, this, [this, view](const QString &title) {
        updateTabTitle(view, title);
    });
    connect(view, &QWebEngineView::urlChanged, this, [this, view](const QUrl &url) {
        if (url != homeUrl()) {
            m_homeViews.remove(view);
        }
        if (view == currentView()) {
            updateAddressBar();
            updateNavigationActions();
        }
    });
    connect(view, &QWebEngineView::loadStarted, this, [this, view] {
        if (view == currentView()) {
            m_progress->setValue(0);
            m_progress->setVisible(true);
            statusBar()->showMessage(QStringLiteral("Загрузка…"));
        }
    });
    connect(view, &QWebEngineView::loadProgress, this, [this, view](const int progress) {
        if (view == currentView()) {
            m_progress->setValue(progress);
        }
    });
    connect(view, &QWebEngineView::loadFinished, this, [this, view](const bool success) {
        if (view == currentView()) {
            m_progress->setVisible(false);
            statusBar()->showMessage(success ? QStringLiteral("Готово")
                                              : QStringLiteral("Не удалось открыть страницу"));
            updateNavigationActions();
        }
    });
    connect(view->page(), &QWebEnginePage::newWindowRequested, this,
            [this](QWebEngineNewWindowRequest &request) {
                auto *newView = addTab({}, true);
                request.openIn(newView->page());
            });
}

QWebEngineView *MainWindow::currentView() const
{
    return qobject_cast<QWebEngineView *>(m_tabs->currentWidget());
}

void MainWindow::openHome(QWebEngineView *view)
{
    if (!view) {
        return;
    }
    m_homeViews.insert(view);
    view->setUrl(homeUrl());
}

void MainWindow::goHome()
{
    openHome(currentView());
}

void MainWindow::navigate(QWebEngineView *view, const QUrl &url)
{
    if (!view || !url.isValid()) {
        return;
    }
    m_homeViews.remove(view);
    view->setUrl(url);
}

void MainWindow::openAddress()
{
    const auto text = m_address->text().trimmed();
    if (text.compare(QLatin1String(kHomeAddress), Qt::CaseInsensitive) == 0) {
        goHome();
        return;
    }
    if (text.isEmpty()) {
        return;
    }
    navigate(currentView(), addressToUrl(text));
}

QUrl MainWindow::addressToUrl(const QString &address) const
{
    const auto text = address.trimmed();
    const bool hasSpaces = text.contains(QRegularExpression(QStringLiteral("\\s")));
    const bool localhost = text.startsWith(QStringLiteral("localhost"), Qt::CaseInsensitive);
    const bool looksLikeHost = text.contains(QLatin1Char('.')) || localhost;

    if (hasSpaces || !looksLikeHost) {
        return QUrl(QStringLiteral("https://www.google.com/search?q=%1")
                        .arg(QString::fromLatin1(QUrl::toPercentEncoding(text))));
    }

    const auto supplied = QUrl::fromUserInput(text);
    if (supplied.scheme() == QStringLiteral("http") || supplied.scheme() == QStringLiteral("https")) {
        return supplied;
    }
    return QUrl(QStringLiteral("https://%1").arg(text));
}

void MainWindow::closeCurrentTab()
{
    const int index = m_tabs->currentIndex();
    if (index >= 0) {
        m_tabs->tabCloseRequested(index);
    }
}

void MainWindow::updateForCurrentTab()
{
    updateAddressBar();
    updateNavigationActions();
    updateZoomLabel();
}

void MainWindow::updateAddressBar()
{
    auto *view = currentView();
    if (!view) {
        m_address->clear();
        return;
    }
    m_address->setText(isHome(view) ? QStringLiteral(kHomeAddress) : view->url().toDisplayString());
}

void MainWindow::updateNavigationActions()
{
    auto *view = currentView();
    const bool hasView = view != nullptr;
    const auto *history = hasView ? view->history() : nullptr;
    m_backAction->setEnabled(history && history->canGoBack());
    m_forwardAction->setEnabled(history && history->canGoForward());
    m_reloadAction->setEnabled(hasView && !isHome(view));
    m_addBookmarkAction->setEnabled(hasView && !isHome(view));
}

void MainWindow::updateTabTitle(QWebEngineView *view, const QString &title)
{
    const auto index = m_tabs->indexOf(view);
    if (index < 0) {
        return;
    }
    const auto safeTitle = title.trimmed().isEmpty() ? displayAddress(view->url()) : title.trimmed();
    m_tabs->setTabText(index, shortTitle(safeTitle));
    if (view == currentView()) {
        setWindowTitle(QStringLiteral("%1 — Veto Browser").arg(shortTitle(safeTitle)));
    }
}

void MainWindow::saveCurrentBookmark()
{
    auto *view = currentView();
    if (!view || isHome(view) || !view->url().isValid()) {
        return;
    }

    QSettings settings;
    auto bookmarks = settings.value(QLatin1String(kBookmarksKey)).toList();
    const auto url = view->url().toString();
    for (const auto &item : bookmarks) {
        const auto entry = item.toStringList();
        if (entry.size() == 2 && entry.at(1) == url) {
            statusBar()->showMessage(QStringLiteral("Страница уже есть в закладках"), 3000);
            return;
        }
    }

    const auto title = view->title().trimmed().isEmpty() ? displayAddress(view->url()) : view->title().trimmed();
    bookmarks.append(QStringList {title, url});
    settings.setValue(QLatin1String(kBookmarksKey), bookmarks);
    statusBar()->showMessage(QStringLiteral("Добавлено в закладки"), 3000);
}

void MainWindow::populateBookmarksMenu()
{
    m_bookmarksMenu->clear();
    m_bookmarksMenu->addAction(m_addBookmarkAction);
    m_bookmarksMenu->addSeparator();

    QSettings settings;
    const auto bookmarks = settings.value(QLatin1String(kBookmarksKey)).toList();
    if (bookmarks.isEmpty()) {
        auto *empty = m_bookmarksMenu->addAction(QStringLiteral("Закладок пока нет"));
        empty->setEnabled(false);
        return;
    }

    for (const auto &item : bookmarks) {
        const auto entry = item.toStringList();
        if (entry.size() != 2) {
            continue;
        }
        auto *action = m_bookmarksMenu->addAction(entry.at(0));
        connect(action, &QAction::triggered, this, [this, url = QUrl(entry.at(1))] {
            navigate(currentView(), url);
        });
    }

    m_bookmarksMenu->addSeparator();
    m_bookmarksMenu->addAction(QStringLiteral("Очистить все закладки"), this, &MainWindow::clearBookmarks);
}

void MainWindow::clearBookmarks()
{
    const auto answer = QMessageBox::question(this,
                                              QStringLiteral("Очистить закладки"),
                                              QStringLiteral("Удалить все сохранённые закладки?"));
    if (answer == QMessageBox::Yes) {
        QSettings settings;
        settings.remove(QLatin1String(kBookmarksKey));
        statusBar()->showMessage(QStringLiteral("Закладки удалены"), 3000);
    }
}

void MainWindow::changeZoomIn()
{
    if (auto *view = currentView()) {
        view->setZoomFactor(qMin(view->zoomFactor() + 0.1, 2.5));
        updateZoomLabel();
    }
}

void MainWindow::changeZoomOut()
{
    if (auto *view = currentView()) {
        view->setZoomFactor(qMax(view->zoomFactor() - 0.1, 0.5));
        updateZoomLabel();
    }
}

void MainWindow::resetZoom()
{
    if (auto *view = currentView()) {
        view->setZoomFactor(1.0);
        updateZoomLabel();
    }
}

void MainWindow::updateZoomLabel()
{
    if (auto *view = currentView()) {
        statusBar()->setToolTip(QStringLiteral("Масштаб: %1%")
                                    .arg(qRound(view->zoomFactor() * 100.0)));
    }
}

bool MainWindow::isHome(const QWebEngineView *view) const
{
    return view && m_homeViews.contains(const_cast<QWebEngineView *>(view));
}

QUrl MainWindow::homeUrl()
{
    return QUrl(QStringLiteral("qrc:/resources/start.html"));
}

QString MainWindow::shortTitle(const QString &title)
{
    constexpr qsizetype maxLength = 32;
    return title.size() <= maxLength ? title : title.left(maxLength - 1) + QStringLiteral("…");
}
