#include "mainwindow.h"

#include <QApplication>
#include <QCoreApplication>
#include <QFile>

int main(int argc, char *argv[])
{
    QCoreApplication::setOrganizationName(QStringLiteral("Veto Browser"));
    QCoreApplication::setOrganizationDomain(QStringLiteral("vetobrowser.local"));
    QCoreApplication::setApplicationName(QStringLiteral("Veto Browser"));
    QCoreApplication::setApplicationVersion(QStringLiteral("1.0.0"));

    QApplication application(argc, argv);
    QFile stylesheet(QStringLiteral(":/resources/style.qss"));
    if (stylesheet.open(QIODevice::ReadOnly | QIODevice::Text)) {
        application.setStyleSheet(QString::fromUtf8(stylesheet.readAll()));
    }

    MainWindow window;
    window.show();
    return application.exec();
}
