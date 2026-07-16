from project_steer.camera import camera_candidates, open_camera
from project_steer.config import AppConfig


class FakeCapture:
    def __init__(self, index: int, working_index: int) -> None:
        self.index = index
        self.working_index = working_index
        self.released = False
        self.settings: list[tuple[int, int]] = []

    def isOpened(self) -> bool:
        return self.index == self.working_index

    def read(self):
        return (True, object()) if self.isOpened() else (False, None)

    def set(self, key: int, value: int) -> None:
        self.settings.append((key, value))

    def release(self) -> None:
        self.released = True


class FakeCv2:
    CAP_DSHOW = 700
    CAP_PROP_FRAME_WIDTH = 1
    CAP_PROP_FRAME_HEIGHT = 2
    CAP_PROP_FPS = 3
    CAP_PROP_BUFFERSIZE = 4

    def __init__(self, working_index: int) -> None:
        self.working_index = working_index
        self.opened_indexes: list[int] = []

    def VideoCapture(self, index: int, backend=None) -> FakeCapture:
        self.opened_indexes.append(index)
        return FakeCapture(index, self.working_index)


def test_camera_candidates_prefer_requested_index_without_duplicates() -> None:
    assert camera_candidates(2, 4) == (2, 0, 1, 3)


def test_open_camera_falls_back_to_a_working_index(monkeypatch) -> None:
    monkeypatch.setattr("project_steer.camera.platform.system", lambda: "Windows")
    cv2 = FakeCv2(working_index=1)
    config = AppConfig(camera_index=3, camera_scan_limit=3)

    session = open_camera(cv2, config)

    assert session.index == 1
    assert session.backend == "DirectShow"
    assert cv2.opened_indexes == [3, 3, 0, 0, 1]
