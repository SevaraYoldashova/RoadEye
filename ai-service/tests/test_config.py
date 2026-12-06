import pytest

from app.config import ConfigError, Settings


def test_defaults():
    s = Settings.from_env({})
    assert s.port == 8000 and s.model_path == "models/best.pt" and s.demo_mode == "auto"
    assert s.confidence_threshold == 0.25 and s.iou_threshold == 0.45 and s.image_size == 640
    assert s.max_image_bytes == 10485760 and s.max_image_pixels == 50000000 and s.label_map_path is None


def test_overrides():
    s = Settings.from_env({"DEMO_MODE": "FALSE", "CONFIDENCE_THRESHOLD": "0.5", "MODEL_NAME": "X", "PORT": "9000"})
    assert s.demo_mode == "false" and s.confidence_threshold == 0.5 and s.model_name == "X" and s.port == 9000
    assert s.display_name == "X"
    assert Settings.from_env({}).display_name == "best"


@pytest.mark.parametrize("env", [{"DEMO_MODE": "maybe"}, {"CONFIDENCE_THRESHOLD": "2"}, {"IMAGE_SIZE": "abc"},
                                 {"PORT": "0"}, {"IOU_THRESHOLD": "0"}])
def test_invalid(env):
    with pytest.raises(ConfigError):
        Settings.from_env(env)
