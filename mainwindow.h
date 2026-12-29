#pragma once

#include <QMainWindow>
#include <QSet>
#include <QUrl>

class QAction;
class QLineEdit;
class QMenu;
class QProgressBar;
class QTabWidget;
class QWebEngineView;

class MainWindow final : public QMainWindow
{
    Q_OBJECT

public:
    explicit MainWindow(QWidget *parent = nullptr);

private slots:
    void createTab();
    void closeCurrentTab();
    void openAddress();
    void goHome();
    void saveCurrentBookmark();
    void populateBookmarksMenu();
    void clearBookmarks();
    void updateForCurrentTab();
    void changeZoomIn();
    void changeZoomOut();
    void resetZoom();

private:
    QWebEngineView *addTab(const QUrl &url = {}, bool select = true);
    QWebEngineView *currentView() const;
    void openHome(QWebEngineView *view);
    void navigate(QWebEngineView *view, const QUrl &url);
    void connectView(QWebEngineView *view);
    void updateTabTitle(QWebEngineView *view, const QString &title);
    void updateNavigationActions();
    void updateAddressBar();
    void updateZoomLabel();
    void setupActions();
    void setupMenus();
    void setupToolbar();
    void setupDownloadHandling();

    QUrl addressToUrl(const QString &address) const;
    bool isHome(const QWebEngineView *view) const;
    static QUrl homeUrl();
    static QString shortTitle(const QString &title);

    QTabWidget *m_tabs = nullptr;
    QLineEdit *m_address = nullptr;
    QProgressBar *m_progress = nullptr;
    QMenu *m_bookmarksMenu = nullptr;
    QAction *m_backAction = nullptr;
    QAction *m_forwardAction = nullptr;
    QAction *m_reloadAction = nullptr;
    QAction *m_homeAction = nullptr;
    QAction *m_addBookmarkAction = nullptr;
    QAction *m_zoomInAction = nullptr;
    QAction *m_zoomOutAction = nullptr;
    QAction *m_resetZoomAction = nullptr;
    QSet<QWebEngineView *> m_homeViews;
};
