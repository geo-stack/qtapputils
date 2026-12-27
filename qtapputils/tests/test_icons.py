# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Copyright © QtAppUtils Project Contributors
# https://github.com/jnsebgosselin/qtapputils
#
# This file is part of QtAppUtils.
# Licensed under the terms of the MIT License.
# -----------------------------------------------------------------------------


"""Tests for the IconManager"""


# ---- Standard imports
from copy import deepcopy
import os.path as osp

# ---- Third party imports
import pytest
import qtawesome as qta
from qtpy.QtGui import QImage, QIcon

# ---- Local imports
from qtapputils.colors import RED, YELLOW
from qtapputils.icons import IconManager
from qtapputils.testing import icons_are_equal


# =============================================================================
# ---- Pytest fixtures
# =============================================================================
LOCAL_ICONS = {
    'alert': osp.join(osp.dirname(__file__), 'alert_icon.tiff')
    }

QTA_ICONS = {
    'home': [
        ('mdi.home',),
        {'scale_factor': 1.3}],
    'save': [
        ('mdi.content-save',),
        {'color': RED, 'scale_factor': 1.2}],
    }


# =============================================================================
# ---- Tests
# =============================================================================
def test_get_qta_icons(qtbot, tmp_path):
    """
    Test that getting qtawesome icons is working as expected.
    """
    IM = IconManager(QTA_ICONS)

    icon = IM.get_icon('home')
    expected_home_img = osp.join(osp.dirname(__file__), 'home_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()

    icon = IM.get_icon('save')
    expected_home_img = osp.join(
        osp.dirname(__file__), 'red_save_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()

    icon = IM.get_icon('save', color=YELLOW)
    expected_home_img = osp.join(
        osp.dirname(__file__), 'yellow_save_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()

    icon = IM.get_icon('save', color='#FF007F')
    expected_home_img = osp.join(
        osp.dirname(__file__), 'pink_save_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()

    # Test that the qta_icons dictionary is not modified by
    # previous call to "get_icon". See jnsebgosselin/qtapputils#6.
    icon = IM.get_icon('save')
    expected_home_img = osp.join(
        osp.dirname(__file__), 'red_save_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()


@pytest.mark.parametrize('color, expected_color', [
    ('gold', '#FFD700'),
    (None, YELLOW),
    ])
@pytest.mark.parametrize('overlay', [{}, {'color': RED}])
def test_multiglyph_icon_color(qtbot, color, expected_color, overlay):
    """Only glyphs without their own color inherit the icon color."""
    glyphs = ('mdi.numeric-2', 'mdi.color-helper')
    options = [{'scale_factor': 1.2, 'offset': (0, -0.12)},
               {'scale_factor': 0.85, 'offset': (0, 0.02), **overlay}]
    qta_icons = {'num_2': [glyphs, {'options': options}]}
    IM = IconManager(qta_icons, default_color=YELLOW)

    expected = qta.icon(*glyphs, options=[
        {'color': expected_color, **option} for option in options])
    icon = IM.get_icon('num_2', color=color)
    assert icons_are_equal(icon, expected)
    assert 'color' not in options[0]


def test_get_local_icons(qtbot, tmp_path):
    """
    Test that getting local icons is working as expected.
    """
    IM = IconManager(QTA_ICONS, LOCAL_ICONS)

    icon = IM.get_icon('alert')
    expected_home_img = osp.join(osp.dirname(__file__), 'alert_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()


def test_get_standard_icon(qtbot):
    """
    Test that getting standard icon is working as expected.
    """
    IM = IconManager()
    assert isinstance(IM.get_standard_icon('SP_MessageBoxCritical'), QIcon)


def test_get_standard_iconsize(qtbot):
    """
    Test that getting standard icon size is working as expected.
    """
    IM = IconManager()
    for constant in ['messagebox', 'small']:
        assert isinstance(IM.get_standard_iconsize(constant), int)


def test_default_icon_color():
    """
    Test that setting a custom default icon color works as expected.

    Regression test for jnsebgosselin/qtapputils#5.
    """
    # We remove the color defined in 'QTA_ICONS' for the 'save' icon.
    qta_icons = deepcopy(QTA_ICONS)
    del qta_icons['save'][1]['color']

    # We pass a custom 'default_color' to the 'IconManager'.
    IM = IconManager(qta_icons, default_color='#FF007F')

    icon = IM.get_icon('save')
    expected_home_img = osp.join(osp.dirname(__file__), 'pink_save_icon.tiff')
    assert QImage(expected_home_img) == icon.pixmap(48).toImage()


if __name__ == "__main__":
    pytest.main(['-x', __file__, '-v', '-rw'])
