# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Copyright © QtAppUtils Project Contributors
# https://github.com/geo-stack/qtapputils
#
# This file is part of QtAppUtils.
# Licensed under the terms of the MIT License.
# -----------------------------------------------------------------------------

"""
Tests for the command edit framework.
"""

# ---- Third party imports
import pytest
from qtpy.QtTest import QSignalSpy

# ---- Local imports
from qtapputils.managers.edits import (
    editmethod, EditCommand, CommandEditController)


# =============================================================================
# ---- Fixtures
# =============================================================================
class AppendValueEdit(EditCommand):
    """An edit command that appends a value to its receiver's values."""

    def __post_init__(self):
        self.post_execute_count = 0

    def __post_execute__(self):
        self.post_execute_count += 1

    def undo(self):
        self.receiver.values.pop()


class Receiver(object):
    """A receiver with no edits controller."""

    def __init__(self):
        self.values = []

    @editmethod(AppendValueEdit)
    def append_value(self, value, factor=1):
        self.values.append(value * factor)
        return value * factor


class ControlledReceiver(Receiver):
    """A receiver with an edits controller."""

    def __init__(self, edits_controller):
        super().__init__()
        self.edits_controller = edits_controller


class DuckTypedEdit(object):
    """
    An edit command that does not inherit EditCommand, but implements its
    'execute', 'undo' and 'redo' methods.
    """

    def __init__(self, values, value):
        self.values = values
        self.value = value

    def execute(self):
        self.values.append(self.value)
        return self.value

    def undo(self):
        self.values.pop()

    def redo(self):
        self.execute()


@pytest.fixture
def controller(qtbot):
    return CommandEditController()


# =============================================================================
# ---- Tests
# =============================================================================
def test_editmethod_without_controller():
    """
    Test that a method decorated with 'editmethod' executes directly when
    its receiver has no edits controller.
    """
    receiver = Receiver()

    assert receiver.append_value(2) == 2
    assert receiver.append_value(3, 2) == 6
    assert receiver.append_value(value=4, factor=3) == 12
    assert receiver.values == [2, 6, 12]

    # Assert that the undecorated method is still available.
    assert Receiver.append_value.__tracked__(receiver, 5) == 5
    assert receiver.values == [2, 6, 12, 5]


def test_editmethod_with_controller(controller):
    """
    Test that a method decorated with 'editmethod' executes with the edits
    controller of its receiver, when it has one.
    """
    receiver = ControlledReceiver(controller)

    assert receiver.append_value(2) == 2
    assert receiver.append_value(3, factor=2) == 6
    assert receiver.values == [2, 6]
    assert controller.undo_count() == 2
    assert controller.redo_count() == 0

    # Assert that the edit commands were created as expected, with the
    # positional arguments of the method mapped to their keyword.
    edit = controller.undo_stack[-1]
    assert isinstance(edit, AppendValueEdit)
    assert edit.receiver is receiver
    assert edit.func is Receiver.append_value.__tracked__
    assert edit.kwargs == {'value': 3, 'factor': 2}
    assert edit.post_execute_count == 1
    assert edit.id != controller.undo_stack[0].id

    # Assert that the undecorated method is not tracked by the controller.
    Receiver.append_value.__tracked__(receiver, 5)
    assert receiver.values == [2, 6, 5]
    assert controller.undo_count() == 2


def test_execute_undo_redo(controller):
    """
    Test that the controller executes, undoes and redoes edits as expected.
    """
    receiver = ControlledReceiver(controller)
    receiver.append_value(1)
    receiver.append_value(2)
    receiver.append_value(3)
    edits = list(controller.undo_stack)

    # Undo the last two edits.
    assert controller.undo() is edits[2]
    assert controller.undo() is edits[1]
    assert receiver.values == [1]
    assert controller.undo_count() == 1
    assert controller.redo_count() == 2

    # Redo the last undone edit.
    assert controller.redo() is edits[1]
    assert receiver.values == [1, 2]
    assert edits[1].post_execute_count == 2
    assert controller.undo_count() == 2
    assert controller.redo_count() == 1

    # Assert that executing a new edit clears the redo stack.
    receiver.append_value(4)
    assert receiver.values == [1, 2, 4]
    assert controller.undo_count() == 3
    assert controller.redo_count() == 0

    # Assert that undo and redo do nothing when their stack is empty.
    assert controller.redo() is None
    for i in range(3):
        controller.undo()
    assert receiver.values == []
    assert controller.undo() is None
    assert controller.undo_count() == 0
    assert controller.redo_count() == 3

    # Assert that the controller works with any command that implements
    # 'execute', 'undo' and 'redo'.
    values = []
    edit = DuckTypedEdit(values, 7)
    assert controller.execute(edit) == 7
    assert values == [7]
    assert controller.undo() is edit
    assert values == []
    assert controller.redo() is edit
    assert values == [7]


def test_undo_limit(qtbot):
    """
    Test that the oldest edits are dropped from the undo stack when the
    undo limit is exceeded.
    """
    controller = CommandEditController(undo_limit=3)
    receiver = ControlledReceiver(controller)
    for value in range(5):
        receiver.append_value(value)
    assert receiver.values == [0, 1, 2, 3, 4]
    assert controller.undo_count() == 3
    assert [edit.kwargs['value'] for edit in controller.undo_stack] == [
        2, 3, 4]

    # Assert that only the edits kept in the undo stack can be undone.
    for i in range(5):
        controller.undo()
    assert receiver.values == [0, 1]
    assert controller.redo_count() == 3

    # Assert that no edit is dropped when the undo limit is -1.
    controller = CommandEditController(undo_limit=-1)
    receiver = ControlledReceiver(controller)
    for value in range(150):
        receiver.append_value(value)
    assert controller.undo_count() == 150


def test_clear(controller):
    """
    Test that clearing the controller empties both the undo and redo stacks
    without altering the receiver.
    """
    receiver = ControlledReceiver(controller)
    receiver.append_value(1)
    receiver.append_value(2)
    receiver.append_value(3)
    controller.undo()
    assert controller.undo_count() == 2
    assert controller.redo_count() == 1

    controller.clear()
    assert controller.undo_count() == 0
    assert controller.redo_count() == 0
    assert receiver.values == [1, 2]
    assert controller.undo() is None
    assert controller.redo() is None


def test_sig_stack_count_changed(controller):
    """
    Test that the controller emits 'sig_stack_count_changed' once, with the
    undo and redo counts, every time its stacks may have changed.
    """
    receiver = ControlledReceiver(controller)
    spy = QSignalSpy(controller.sig_stack_count_changed)

    receiver.append_value(1)
    receiver.append_value(2)
    controller.undo()
    controller.redo()
    controller.undo()
    controller.add(AppendValueEdit(receiver, Receiver.append_value, value=3))
    controller.clear()
    controller.undo()
    controller.redo()

    assert [list(args) for args in spy] == [
        [1, 0],  # execute
        [2, 0],  # execute
        [1, 1],  # undo
        [2, 0],  # redo
        [1, 1],  # undo
        [2, 0],  # add
        [0, 0],  # clear
        [0, 0],  # undo with an empty undo stack
        [0, 0],  # redo with an empty redo stack
        ]


if __name__ == "__main__":
    pytest.main(['-x', __file__, '-vv', '-rw'])
