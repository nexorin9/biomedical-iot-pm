"""Base adapter abstract class for all data adapters."""

from abc import ABC, abstractmethod
from typing import Any


class BaseAdapter(ABC):
    """Abstract base class for all data adapters.

    All adapters must implement the load() method to fetch and
    standardize data from their respective sources.
    """

    @abstractmethod
    def load(self, *args: Any, **kwargs: Any) -> Any:
        """Load and return data from the source.

        Args:
            *args: Positional arguments specific to the adapter.
            **kwargs: Keyword arguments specific to the adapter.

        Returns:
            Standardized data structure.
        """
        raise NotImplementedError("Subclasses must implement load()")
