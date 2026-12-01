"""Pass/fail limits used to validate a device."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    """
    The limits a device must stay within to pass validation.

    The defaults are only a starting point. Choose limits that fit
    the study the device will be used for.
    """

    max_accuracy_deg: float = 1.0
    max_precision_deg: float = 1.0
    max_data_loss: float = 0.10

    def __post_init__(self):
        if self.max_accuracy_deg <= 0 or self.max_precision_deg <= 0:
            raise ValueError("accuracy and precision limits must be positive")

        if not 0 <= self.max_data_loss <= 1:
            raise ValueError("the data loss limit must be between 0 and 1")


DEFAULT_THRESHOLDS = Thresholds()