# pylint: skip-file
from __future__ import absolute_import
from zope.interface import Attribute, Interface


class ITranslationsStorage(Interface):
    """ Provide storage (as a mapping) for translations

    Keys will be the language codes
    """

    def __getitem__(key):
        """Return the value stored for the given key"""

    def __setitem__(key, value):
        """Store the value for the given key"""

    def __delitem__(key):
        """Remove the value stored for the given key"""

    def __contains__(key):
        """Return True if a value is stored for the given key"""

    def __len__():
        """Return the number of stored items"""

    def __iter__():
        """Iterate over the stored keys"""

    def get(key, default=None):
        """Return the value stored for the given key, or default"""

    def keys():
        """Return the stored keys"""

    def items():
        """Return (key, value) pairs for the stored items"""

    def values():
        """Return the stored values"""


class ITranslationRequestsStorage(Interface):
    """Provide persistent external-reference to text mappings.

    Implemented by an OOBTree-based storage; the mapping protocol (including
    ``__contains__`` so ``in``/``not in`` can be used) is declared here.
    """

    def __getitem__(key):
        """Return the value stored for the given key"""

    def __setitem__(key, value):
        """Store the value for the given key"""

    def __delitem__(key):
        """Remove the value stored for the given key"""

    def __contains__(key):
        """Return True if a value is stored for the given key"""

    def __len__():
        """Return the number of stored items"""

    def __iter__():
        """Iterate over the stored keys"""

    def get(key, default=None):
        """Return the value stored for the given key, or default"""


class ITranslationContext(Interface):
    """
    """

    language = Attribute(u"Language code")
