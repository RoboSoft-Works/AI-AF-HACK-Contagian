"""The runtime configuration source. Read values with CONFIG["KEY"].

dynaload() searches upward for config._THIS_IS_*_ENV_.sh at the repo root,
and falls back to OS mode when ENV_LABEL is set. With neither, startup fails.
"""

from totodev_pub.app_config_root_class import AppConfigRootClass

CONFIG = AppConfigRootClass.dynaload(__file__)
