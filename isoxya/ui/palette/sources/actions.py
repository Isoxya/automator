# -*- coding: utf-8 -*-
"""Action names, action ids, settings and placement for the palette."""

from isoxya import variables as variable_module
from isoxya.actions.localization import (
    action_summary, action_title, option_display_label, param_help,
    param_label,
)
from isoxya.actions.registry import (
    ACTION_SPECS, get_spec, param_options,
)
from isoxya.actions.spec import ParamType
from isoxya.actions.tree import (
    ActionTreeError, action_path, is_block_action, walk_actions,
)
from isoxya.command_engine.definitions import (
    ACTION_PLACEMENT_KEYS, PLACEMENT_LABELS,
)
from isoxya.command_engine.language import (
    SEPARATOR, canonical_action_name, escape_piece,
)
from isoxya.i18n import _


def _is_block(action):
    return is_block_action(action)


def action_by_id(palette, reference):
    try:
        return action_path(palette.actions, reference)[1]
    except ActionTreeError:
        return None


def resolve_action(palette, reference):
    """The action a reference names, by its id or by its action name."""
    reference = str(reference or "")
    action = action_by_id(palette, reference) if reference else None
    if action is not None:
        return str(action.get("name", "")), action
    return canonical_action_name(reference), None


def action_name_entries(typing, more=True):
    """Every action the catalog knows, narrowed by what is typed."""
    needle = str(typing or "").strip().lower()
    entries = []
    for spec in ACTION_SPECS:
        title = action_title(spec.name)
        detail = action_summary(spec.summary)
        if needle and not any(
                needle in text.lower()
                for text in (spec.name, title, spec.summary, detail)):
            continue
        if spec.is_block:
            detail = _('Block · {detail}').format(detail=(detail))
        if spec.danger:
            detail = _('Runs code · {detail}').format(detail=(detail))
        insert = spec.name + (SEPARATOR if more else "")
        entries.append((spec.name, detail, insert))
    return entries


def placement_key_entries(typing=""):
    """The places a pasted action can go."""
    needle = str(typing or "").strip().lower()
    entries = []
    for key in ACTION_PLACEMENT_KEYS:
        label = PLACEMENT_LABELS[key]
        if needle and needle not in key and needle not in label.lower():
            continue
        entries.append((f"{key}=", label, f"{key}="))
    return entries


def _project_value(palette, param):
    """The value a project gives a setting, when it follows one."""
    key = str(getattr(param, "project_default", "") or "")
    config = getattr(palette, "webdriver_config", None)
    if not key or not isinstance(config, dict):
        return ""
    return str(config.get(key) or "")


def param_key_entries(palette, reference, provided, typing="",
                      allow_placement=False):
    """The settings the chosen action takes, from its schema."""
    name, action = resolve_action(palette, reference)
    spec = get_spec(name)
    if spec is None:
        return []
    needle = str(typing or "").strip().lower()
    entries = []
    for param in spec.params_with_retry:
        label_text = param_label(param)
        if needle and not any(
                needle in text.lower()
                for text in (param.key, param.label, label_text)):
            continue
        current = provided.get(param.key)
        if current in (None, "") and action is not None:
            current = action.get(param.key)
        if current in (None, "") and action is None:
            # A new action will take what the project chooses.
            current = _project_value(palette, param)
        detail = label_text
        if current not in (None, ""):
            detail = _("{label} (now: {current})").format(
                label=detail, current=current)
        if param.required:
            detail = _("{label} · required").format(label=detail)
        help_text = param_help(param)
        if help_text:
            detail = _("{label} — {help}").format(
                label=detail, help=help_text)
        entries.append((f"{param.key}=", detail, f"{param.key}="))

    if (allow_placement
            and not any(key in provided for key in ACTION_PLACEMENT_KEYS)):
        for key in ACTION_PLACEMENT_KEYS:
            label = PLACEMENT_LABELS[key]
            if needle and needle not in key and needle not in label.lower():
                continue
            entries.append((f"{key}=", label, f"{key}="))
    return entries


def action_choice_entries(palette, typing="", only=None,
                          insert_separator=False):
    """The actions of the workflow as palette entries, keyed by id."""
    needle = typing.strip().lstrip("#@").lower()
    entries = []
    for action, parent, depth in walk_actions(palette.actions):
        if only is not None and not only(action):
            continue
        action_id = str(action.get("id") or "")
        name = str(action.get("name", ""))
        if not action_id:
            continue
        if needle and not (action_id.lower().startswith(needle)
                           or needle in name.lower()):
            continue
        spec = get_spec(name)
        first = ""
        if spec is not None and spec.params:
            first = action.get(spec.params[0].key, "")
        detail = "    " * depth + (
            "▾ " if _is_block(action) else "") + action_title(name)
        if first not in (None, ""):
            detail = _("{action} — {value}").format(
                action=detail, value=variable_module.describe(first))
        if parent is not None:
            detail = _("{action}  (inside {parent})").format(
                action=detail, parent=parent.get("id", "?"))
        insert = action_id + (SEPARATOR if insert_separator else "")
        entries.append((action_id, detail, insert))
    return entries


def param_value_entries(palette, param, typing):
    """The values a setting accepts, taken from its schema."""
    needle = str(typing or "").strip()
    options = [str(option) for option in param_options(param)]
    label_text = param_label(param)
    if options:
        chosen = _project_value(palette, param)
        if chosen in options:
            # What the project uses is the one most likely wanted.
            options = [chosen] + [option for option in options
                                  if option != chosen]
        entries = []
        for option in options:
            option_label = option_display_label(param, option)
            if (needle.lower() not in option.lower()
                    and needle.lower() not in option_label.lower()):
                continue
            detail = _("{label}: {option}").format(
                label=label_text, option=option_label)
            if option == chosen:
                detail = _("{label}: {option} · project default").format(
                    label=label_text, option=option_label)
            entries.append((option, detail,
                            f"{param.key}={escape_piece(option)}{SEPARATOR}"))
        return entries

    if param.type is ParamType.BOOLEAN:
        return [
            (value,
             _("{label}: {value}").format(label=label_text, value=value),
             f"{param.key}={value}{SEPARATOR}")
            for value in variable_module.value_choices_for(param.type.value)
            if needle.lower() in value
        ]

    if param.type in (ParamType.VARIABLE, ParamType.FILE_LIST):
        from isoxya.ui.palette.sources.variables import (
            variable_candidates,
        )
        accepts = param.accepts
        if param.type is ParamType.FILE_LIST and not accepts:
            accepts = (str,)
        entries = []
        for name, value in variable_candidates(palette, accepts):
            if needle.lower().lstrip("@") not in name.lower():
                continue
            reference = param.ref_prefix + name
            entries.append(
                (reference,
                 _("{label}: {description}").format(
                     label=label_text,
                     description=variable_module.describe(value)),
                 f"{param.key}={escape_piece(reference)}{SEPARATOR}"))
        return entries

    return [(f"{param.key}=",
             _('{label} — type a value, or @variable.').format(
                 label=label_text),
             f"{param.key}=")]
