from krita import Krita, Extension, DockWidgetFactory, DockWidgetFactoryBase
from .docker_3d import Krita3DDocker, open_3d_studio_window

DOCKER_ID = "krita_3d_studio_docker"


class Krita3DStudioExtension(Extension):
    def __init__(self, parent):
        super().__init__(parent)

    def setup(self):
        pass

    def createActions(self, window):
        action = window.createAction("krita_3d_studio_win", "3D Studio (Ventana Grande)", "tools/scripts")
        action.triggered.connect(open_3d_studio_window)


instance = Krita.instance()
instance.addExtension(Krita3DStudioExtension(instance))

dock_widget_factory = DockWidgetFactory(
    DOCKER_ID,
    DockWidgetFactoryBase.DockRight,
    Krita3DDocker
)
instance.addDockWidgetFactory(dock_widget_factory)
