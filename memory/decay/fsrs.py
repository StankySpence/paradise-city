"""
FSRS-6 Algorithm Implementation - Paradise City Memory v2

Free Spaced Repetition Scheduler (FSRS) version 6.

This is a Python implementation of the FSRS-6 algorithm, based on the open-source
FSRS implementations used in Anki and other spaced repetition tools.

Algorithm paper: https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm
Reference impl: https://github.com/open-spaced-repetition/py-fsrs

Key formulas:
    Retrievability: R(t, S) = (1 + t / (9 * S))^(-1)
    Next interval: I = S * (ln(request_retention) / ln(0.9))

Rating scale:
    1 = Again (complete failure to recall)
    2 = Hard (recalled with significant difficulty)
    3 = Good (recalled with some effort)
    4 = Easy (recalled effortlessly)

Usage:
    from memory.decay.fsrs import FSRS, Rating

    fsrs = FSRS()

    # Calculate next review interval
    interval = fsrs.next_interval(stability=1.0, difficulty=0.3, rating=Rating.GOOD)

    # Calculate current retrievability
    r = fsrs.retrievability(stability=10.0, elapsed_days=5)

    # Full state update
    new_s, new_d = fsrs.update(
        stability=1.0,
        difficulty=0.3,
        rating=Rating.GOOD,
        elapsed_days=1.0
    )
"""

import math
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional


class Rating(IntEnum):
    """
    Review rating scale for FSRS-6.

    1 = Again: Complete failure to recall
    2 = Hard: Recalled with significant difficulty
    3 = Good: Recalled with some effort (default/normal)
    4 = Easy: Recalled effortlessly
    """

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


# FSRS-6 default weights (21 parameters)
# Trained on 20+ million reviews from Anki users
DEFAULT_WEIGHTS = [
    0.40255,  # w[0]: Initial stability for Again
    1.18385,  # w[1]: Initial stability for Hard
    3.173,    # w[2]: Initial stability for Good
    15.69105, # w[3]: Initial stability for Easy
    7.1949,   # w[4]: Difficulty weight
    0.5345,   # w[5]: Difficulty weight
    1.4604,   # w[6]: Difficulty weight
    0.0046,   # w[7]: Stability weight for success
    1.54575,  # w[8]: Stability weight
    0.1192,   # w[9]: Stability weight
    1.01925,  # w[10]: Stability weight
    1.9395,   # w[11]: Stability weight for failure
    0.11,     # w[12]: Stability weight
    0.29605,  # w[13]: Stability weight
    2.2698,   # w[14]: Stability weight
    0.2315,   # w[15]: Stability weight
    2.9898,   # w[16]: Stability weight
    0.51655,  # w[17]: Stability weight for short-term
    0.6621,   # w[18]: Stability weight
    0.0,      # w[19]: Reserved
    0.0,      # w[20]: Reserved
]


@dataclass
class FSRSState:
    """
    FSRS state after a review.

    Attributes:
        stability: New stability value (days)
        difficulty: New difficulty value (0-1)
        interval: Recommended review interval (days)
        retrievability: Predicted retrievability at next review
    """

    stability: float
    difficulty: float
    interval: float
    retrievability: float


class FSRS:
    """
    FSRS-6 (Free Spaced Repetition Scheduler) algorithm.

    This is a memory decay model that predicts when a memory will be
    forgotten and calculates optimal review intervals.

    Attributes:
        w: Weight parameters (21 values)
        request_retention: Target retention rate (default: 0.9)
        maximum_interval: Maximum interval in days (default: 365)
    """

    def __init__(
        self,
        weights: Optional[list[float]] = None,
        request_retention: float = 0.9,
        maximum_interval: int = 365,
    ):
        """
        Initialize FSRS.

        Args:
            weights: Custom weights (21 values). Uses defaults if None.
            request_retention: Target retention rate (0-1). Default 0.9.
            maximum_interval: Maximum interval in days. Default 365.
        """
        self.w = weights if weights is not None else DEFAULT_WEIGHTS.copy()
        self.request_retention = request_retention
        self.maximum_interval = maximum_interval

        # Validate weights
        if len(self.w) != 21:
            raise ValueError(f"FSRS-6 requires exactly 21 weights, got {len(self.w)}")

    def retrievability(self, stability: float, elapsed_days: float) -> float:
        """
        Calculate retrievability (probability of recall).

        Uses the power forgetting curve from FSRS-6:
        R(t, S) = (1 + t / (9 * S))^(-1)

        Args:
            stability: Current stability in days
            elapsed_days: Days since last review

        Returns:
            Retrievability between 0 and 1
        """
        if stability <= 0:
            return 0.0
        if elapsed_days <= 0:
            return 1.0

        # FSRS-6 power forgetting curve
        # The factor 9 is derived from the condition R(S) = 0.9
        return (1 + elapsed_days / (9 * stability)) ** -1

    def next_interval(
        self,
        stability: float,
        difficulty: float,
        rating: int,
        elapsed_days: float = 0.0,
    ) -> float:
        """
        Calculate the next review interval.

        The interval is calculated to achieve the target retention rate.

        Args:
            stability: Current stability in days
            difficulty: Current difficulty (0-1)
            rating: Review rating (1-4)
            elapsed_days: Days since last review (for state update)

        Returns:
            Next interval in days (float)
        """
        # First update stability based on the review
        new_stability, _ = self._update_state(
            stability, difficulty, rating, elapsed_days or stability
        )

        # Calculate interval to hit target retention
        # I = S * (ln(request_retention) / ln(0.9))
        interval = new_stability * (
            math.log(self.request_retention) / math.log(0.9)
        )

        # Clamp to valid range
        return min(max(1.0, interval), float(self.maximum_interval))

    def next_difficulty(self, difficulty: float, rating: int) -> float:
        """
        Calculate new difficulty after a review.

        Difficulty increases on failures (Again/Hard) and decreases on
        successes (Good/Easy).

        Args:
            difficulty: Current difficulty (0-1)
            rating: Review rating (1-4)

        Returns:
            New difficulty (0-1)
        """
        # Mean reversion: difficulty tends toward a baseline
        # The rating shifts it up or down
        new_difficulty = self.w[6] * self._init_difficulty(Rating.GOOD) + (
            1 - self.w[6]
        ) * (difficulty - self.w[5] * (rating - 3))

        # Clamp to valid range
        return min(max(0.0, new_difficulty), 1.0)

    def next_stability(
        self,
        stability: float,
        difficulty: float,
        rating: int,
        retrievability: Optional[float] = None,
    ) -> float:
        """
        Calculate new stability after a review.

        Args:
            stability: Current stability in days
            difficulty: Current difficulty (0-1)
            rating: Review rating (1-4)
            retrievability: Current retrievability (auto-calculated if None)

        Returns:
            New stability in days
        """
        if retrievability is None:
            retrievability = 1.0  # Assume just reviewed

        new_stability, _ = self._update_state(
            stability, difficulty, rating,
            elapsed_days=stability if retrievability >= 0.99 else stability * (1 - retrievability)
        )
        return new_stability

    def update(
        self,
        stability: float,
        difficulty: float,
        rating: int,
        elapsed_days: float,
    ) -> FSRSState:
        """
        Full state update after a review.

        This is the main entry point for updating memory state.

        Args:
            stability: Current stability in days
            difficulty: Current difficulty (0-1)
            rating: Review rating (1-4)
            elapsed_days: Days since last review

        Returns:
            FSRSState with new stability, difficulty, interval, and retrievability
        """
        new_stability, new_difficulty = self._update_state(
            stability, difficulty, rating, elapsed_days
        )

        # Calculate interval to achieve target retention
        interval = new_stability * (
            math.log(self.request_retention) / math.log(0.9)
        )
        interval = min(max(1.0, interval), float(self.maximum_interval))

        # Retrievability at scheduled review time
        retrievability = self.retrievability(new_stability, interval)

        return FSRSState(
            stability=new_stability,
            difficulty=new_difficulty,
            interval=interval,
            retrievability=retrievability,
        )

    def initial_state(self, rating: int = Rating.GOOD) -> FSRSState:
        """
        Calculate initial state for a new memory.

        Args:
            rating: Initial rating (typically GOOD for new items)

        Returns:
            FSRSState with initial values
        """
        stability = self._init_stability(rating)
        difficulty = self._init_difficulty(rating)

        # Calculate initial interval
        interval = stability * (
            math.log(self.request_retention) / math.log(0.9)
        )
        interval = min(max(1.0, interval), float(self.maximum_interval))

        return FSRSState(
            stability=stability,
            difficulty=difficulty,
            interval=interval,
            retrievability=self.request_retention,
        )

    def _init_stability(self, rating: int) -> float:
        """Calculate initial stability for a new item."""
        # w[0-3] are initial stability values for each rating
        rating_idx = min(max(rating - 1, 0), 3)
        return max(0.1, self.w[rating_idx])

    def _init_difficulty(self, rating: int) -> float:
        """Calculate initial difficulty for a new item."""
        # D0 = w[4] - e^(w[5] * (rating - 1)) + 1
        return max(
            0.0,
            min(
                1.0,
                self.w[4] - math.exp(self.w[5] * (rating - 1)) + 1,
            ),
        )

    def _update_state(
        self,
        stability: float,
        difficulty: float,
        rating: int,
        elapsed_days: float,
    ) -> tuple[float, float]:
        """
        Internal state update.

        Returns:
            (new_stability, new_difficulty)
        """
        # Calculate current retrievability
        r = self.retrievability(stability, elapsed_days)

        # Update difficulty
        new_difficulty = self.next_difficulty(difficulty, rating)

        # Update stability based on success or failure
        if rating == Rating.AGAIN:
            # Failed review - stability decreases
            new_stability = self._stability_after_failure(
                stability, difficulty, r
            )
        else:
            # Successful review - stability increases
            new_stability = self._stability_after_success(
                stability, difficulty, r, rating
            )

        return new_stability, new_difficulty

    def _stability_after_success(
        self,
        stability: float,
        difficulty: float,
        retrievability: float,
        rating: int,
    ) -> float:
        """
        Calculate stability after a successful review (Hard/Good/Easy).

        S'_success = S * (e^(w[7]) * (11 - D) * S^(-w[8]) * (e^(w[9] * (1 - R)) - 1) * hard_penalty * easy_bonus + 1)
        """
        # Hard penalty / Easy bonus multipliers
        hard_penalty = 1.0 if rating != Rating.HARD else self.w[15]
        easy_bonus = 1.0 if rating != Rating.EASY else self.w[16]

        # Core stability update formula
        new_stability = stability * (
            math.exp(self.w[7])
            * (11 - difficulty * 10)  # Scale difficulty to 0-10 range
            * (stability ** -self.w[8])
            * (math.exp(self.w[9] * (1 - retrievability)) - 1)
            * hard_penalty
            * easy_bonus
            + 1
        )

        return max(0.1, new_stability)

    def _stability_after_failure(
        self,
        stability: float,
        difficulty: float,
        retrievability: float,
    ) -> float:
        """
        Calculate stability after a failed review (Again).

        S'_fail = w[11] * D^(-w[12]) * ((S + 1)^w[13] - 1) * e^(w[14] * (1 - R))
        """
        new_stability = (
            self.w[11]
            * ((difficulty * 10 + 1) ** -self.w[12])  # Scale difficulty
            * ((stability + 1) ** self.w[13] - 1)
            * math.exp(self.w[14] * (1 - retrievability))
        )

        return max(0.1, min(stability, new_stability))  # Can't exceed previous stability

    def __repr__(self) -> str:
        return (
            f"FSRS(request_retention={self.request_retention}, "
            f"maximum_interval={self.maximum_interval})"
        )


# Convenience functions for simple usage
def calculate_retrievability(stability: float, elapsed_days: float) -> float:
    """Calculate retrievability using default FSRS instance."""
    return FSRS().retrievability(stability, elapsed_days)


def calculate_interval(
    stability: float, difficulty: float, rating: int
) -> float:
    """Calculate next interval using default FSRS instance."""
    return FSRS().next_interval(stability, difficulty, rating)
