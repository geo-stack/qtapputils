# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Copyright © QtAppUtils Project Contributors
# https://github.com/geo-stack/qtapputils
#
# This file is part of QtAppUtils.
# Licensed under the terms of the MIT License.
# -----------------------------------------------------------------------------

"""
A command edit framework to execute, undo and redo tracked edits.
"""

from __future__ import annotations
from typing import Callable

# ---- Standard imports
import inspect
import functools
from abc import ABC
import uuid

# ---- Third party imports
from qtpy.QtCore import QObject, Signal


def editmethod(edit_cmd_cls):
    """
    A decorator for methods that we want to track with the command edit
    controller.

    If the receiver of the decorated method has an 'edits_controller'
    attribute, the edit command is executed with that controller, so that
    it can be undone and redone. Otherwise, the edit command is executed
    directly.

    Parameters
    ----------
    edit_cmd_cls : EditCommand
        A subclass of EditCommand that will be used to execute, undo and redo
        the action of the decorated method.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            # The EditCommand object only accept keyword arguments, so we
            # need to map the positional arguments to their keyword.
            kwargs = dict(
                inspect.signature(func)
                .bind(*args, **kwargs)
                .arguments
                )
            receiver = kwargs.pop(next(iter(kwargs)))

            # Execute the command with the controller if it exists, else
            # from the command directly.
            if hasattr(receiver, 'edits_controller'):
                return receiver.edits_controller.execute(
                    edit_cmd_cls(receiver, func, **kwargs))
            else:
                return edit_cmd_cls(receiver, func, **kwargs).execute()

        # We store func in the wrapper so that we are still able to make call
        # to the undecorated function or method.
        wrapper.__tracked__ = func
        return wrapper
    return decorator


class EditCommand(ABC):
    """
    A base edit command class.

    All edit commands *must* inherit this class and reimplement its interface.

    Attributes
    ----------
    receiver : object
        The object that owns the method that is executed by the edit command.
    func: Callable
        The method of the receiver that is executed by the edit command.
    **kwargs :
        The keyword-only arguments of the receiver's method that is executed by
        the edit command.
    """

    def __init__(self, receiver: object, func: Callable, **kwargs):
        self.receiver = receiver
        self.func = func
        self.kwargs = kwargs
        self.id = uuid.uuid4()
        self.__post_init__()

    def __post_init__(self):
        pass

    def __post_execute__(self):
        pass

    def execute(self):
        func_return = self.func(self.receiver, **self.kwargs)
        self.__post_execute__()
        return func_return

    def undo(self):
        """Undo this edit."""
        pass

    def redo(self):
        """Redo this edit."""
        self.execute()


def stackmethod(func: Callable):
    """
    A decorator function for methods that alter the undo or redo stack count.
    """
    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        func_return = func(self, *args, **kwargs)
        self.sig_stack_count_changed.emit(
            self.undo_count(), self.redo_count())
        return func_return

    # We store func in the wrapper so that we are still able to make call
    # to the undecorated function or method.
    wrapper.__tracked__ = func

    return wrapper


class CommandEditController(QObject):
    # A signal to return the number of edits on the undo and redo stacks.
    sig_stack_count_changed = Signal(int, int)

    def __init__(self, undo_limit: int = 100):
        """
        Initialize the command edit controller.

        Parameters
        ----------
        undo_limit : int, optional
            Maximum number of commands to keep in the undo stack.
            When exceeded, oldest commands are removed. Set to -1 for
            unlimited (not recommended for memory-intensive commands).
            Default is 100.
        """
        super().__init__()
        self.undo_stack = []
        self.redo_stack = []
        self._undo_limit = max(-1, undo_limit)

    def undo_count(self):
        """Return the number of edits in the undo stack."""
        return len(self.undo_stack)

    def redo_count(self):
        """Return the number of edits in the redo stack."""
        return len(self.redo_stack)

    @stackmethod
    def add(self, edit: EditCommand):
        """Add a command to the stack."""
        self.redo_stack.clear()
        self.undo_stack.append(edit)

        # Remove oldest commands if stack exceeds limit.
        if self._undo_limit > 0 and len(self.undo_stack) > self._undo_limit:
            # Remove from the beginning (oldest commands)
            self.undo_stack.pop(0)

    @stackmethod
    def execute(self, edit: EditCommand):
        """Execute and return the given edit."""
        results = edit.execute()
        self.add.__tracked__(self, edit)
        return results

    @stackmethod
    def undo(self):
        """Undo and return the last edit added to the undo stack."""
        if not self.undo_stack:
            return
        edit = self.undo_stack.pop()
        edit.undo()
        self.redo_stack.append(edit)
        return edit

    @stackmethod
    def redo(self):
        """Redo and return the last edit added to the undo stack."""
        if not self.redo_stack:
            return
        edit = self.redo_stack.pop()
        edit.redo()
        self.undo_stack.append(edit)
        return edit

    @stackmethod
    def clear(self):
        """Clear all edits from the undo and redo stacks."""
        self.undo_stack.clear()
        self.redo_stack.clear()
