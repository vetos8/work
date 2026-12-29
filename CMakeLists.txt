cmake_minimum_required(VERSION 3.21)

project(VetoBrowser VERSION 1.0.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Qt6 6.5 REQUIRED COMPONENTS Core Gui Widgets WebEngineWidgets)

qt_standard_project_setup()

qt_add_executable(VetoBrowser
    WIN32
    main.cpp
    mainwindow.h
    mainwindow.cpp
    resources/resources.qrc
)

target_link_libraries(VetoBrowser PRIVATE
    Qt6::Core
    Qt6::Gui
    Qt6::Widgets
    Qt6::WebEngineWidgets
)

set_target_properties(VetoBrowser PROPERTIES
    WIN32_EXECUTABLE TRUE
    MACOSX_BUNDLE TRUE
    MACOSX_BUNDLE_BUNDLE_VERSION ${PROJECT_VERSION}
    MACOSX_BUNDLE_SHORT_VERSION_STRING ${PROJECT_VERSION_MAJOR}.${PROJECT_VERSION_MINOR}
)

install(TARGETS VetoBrowser
    BUNDLE DESTINATION .
    RUNTIME DESTINATION .
)
