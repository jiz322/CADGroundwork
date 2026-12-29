"""Read the active SOLIDWORKS configuration. No open, resolve, set or save calls."""

import hashlib
from pathlib import Path

import pythoncom as com
from win32com.client import dynamic


def wrap(value):
    if isinstance(value, com.TypeIIDs[com.IID_IDispatch]):
        return dynamic.Dispatch(value)
    return value


def call(obj, name, *args):
    # Explicit invocation avoids late binding treating a zero-argument method
    # as a property. This also works without generating Python COM wrappers.
    ole = obj._oleobj_
    return wrap(
        ole.Invoke(ole.GetIDsOfNames(name), 0, com.DISPATCH_METHOD, True, *args)
    )


def session(pid):
    table, context = com.GetRunningObjectTable(), com.CreateBindCtx(0)
    matches = {}
    for entry in table.EnumRunning():
        try:
            name = entry.GetDisplayName(context, None).lower()
        except com.com_error:
            continue
        number = name.removeprefix("solidworks_pid_")
        if name != number and number.isdecimal():
            matches[int(number)] = entry
    if pid is None and len(matches) == 1:
        pid = next(iter(matches))
    if pid not in matches:
        raise ValueError(
            f"Select one running SOLIDWORKS session with --pid from {sorted(matches)}"
        )
    app = wrap(table.GetObject(matches[pid]).QueryInterface(com.IID_IDispatch))
    if call(app, "GetProcessID") != pid:
        raise RuntimeError("SOLIDWORKS process changed during connection")
    return app


def dimension_row(doc, dim):
    name = call(dim, "GetNameForSelection")
    owner = call(dim, "GetFeatureOwner")
    kind = call(dim, "GetType")  # swDimensionParamType_e, system units are m / rad
    unit, scale = {0: ("mm", 1000), 1: ("rad", 1), 2: ("count", 1)}.get(
        kind, ("unknown", 1)
    )
    state = int(dim.DrivenState)
    reasons = []
    if kind != 0:
        reasons.append("not a length")
    if state != 2 or call(dim, "IsReference"):
        reasons.append("not driving")
    if dim.ReadOnly:
        reasons.append("read-only")
    if call(dim, "IsDesignTableDimension"):
        reasons.append("design table")
    if owner is None or call(owner, "IsSuppressed2", 1, None) != (False,):
        reasons.append("suppressed or unknown owner")
    found = call(doc, "Parameter", name)
    if found is None or found.FullName != dim.FullName:
        reasons.append("cannot resolve exact parameter")
    return dict(
        name=name,
        full_name=dim.FullName,
        unit=unit,
        value=dim.SystemValue * scale,
        driven_state=state,
        feature_type=call(owner, "GetTypeName2") if owner is not None else None,
        blockers=reasons,
    )


def feature_data(doc, assembly):
    dimensions, mates = {}, []
    feature = call(doc, "FirstFeature")
    while feature is not None:
        display = call(feature, "GetFirstDisplayDimension")
        while display is not None:
            dim = call(display, "GetDimension2", 0)
            if dim is not None:
                # An absorbed sketch can be listed again under its extrusion.
                if dim.FullName not in dimensions:
                    dimensions[dim.FullName] = dimension_row(doc, dim)
            display = call(feature, "GetNextDisplayDimension", display)
        if assembly and call(feature, "GetTypeName2") == "MateGroup":
            sub = call(feature, "GetFirstSubFeature")
            while sub is not None:
                kind = call(sub, "GetTypeName2")
                if kind.startswith("Mate"):
                    refs = []
                    active = call(sub, "IsSuppressed2", 1, None) == (False,)
                    mate = call(sub, "GetSpecificFeature2") if active else None
                    if mate is not None:
                        for i in range(call(mate, "GetMateEntityCount")):
                            entity = call(mate, "MateEntity", i)
                            comp = (
                                entity.ReferenceComponent
                                if entity is not None
                                else None
                            )
                            refs.append(comp.Name2 if comp is not None else None)
                    mates.append(
                        dict(name=sub.Name, kind=kind, active=active, components=refs)
                    )
                sub = call(sub, "GetNextSubFeature")
        feature = call(feature, "GetNextFeature")
    return sorted(dimensions.values(), key=lambda d: d["full_name"]), mates


def describe(doc, path, relative, config):
    if (
        Path(call(doc, "GetPathName")).resolve() != path
        or doc.ConfigurationManager.ActiveConfiguration.Name != config
    ):
        raise ValueError("loaded document or configuration differs from reference")
    assembly = call(doc, "GetType") == 2
    with path.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    blockers = []
    if doc.Extension.NeedsRebuild2 != 0:
        blockers.append("needs rebuild")
    if call(doc, "IsOpenedViewOnly"):
        blockers.append("view only")
    manager = call(doc, "GetEquationMgr")
    count = call(manager, "GetCount")
    if count:
        blockers.append("equations or global variables")
    if call(doc.Extension, "HasDesignTable"):
        blockers.append("design table")
    if call(doc.Extension, "ListExternalFileReferencesCount") != 0:
        blockers.append("external references")
    if call(doc, "GetConfigurationCount") != 1:
        blockers.append("multiple configurations")
    dimensions, mates = feature_data(doc, assembly)
    return dict(
        file=relative,
        configuration=config,
        kind="assembly" if assembly else "part",
        sha256=sha,
        dirty=call(doc, "GetSaveFlag"),
        blockers=blockers,
        equation_count=count,
        dimensions=dimensions,
        mates=mates,
        occurrences=[],
    )


def scan_active(app, path):
    doc = app.ActiveDoc
    if (
        doc is None
        or path.suffix.lower() != ".sldasm"
        or call(doc, "GetType") != 2
        or Path(call(doc, "GetPathName")).resolve() != path
    ):
        raise ValueError("Activate the specified saved assembly in SOLIDWORKS first")
    config = doc.ConfigurationManager.ActiveConfiguration
    name = config.Name
    root = call(config, "GetRootComponent3", False)
    if root is None:
        raise ValueError("No resolved root for this configuration")

    docs = {(path, name): describe(doc, path, path.name, name)}
    unresolved = []

    def walk(parent):
        for child in call(parent, "GetChildren") or ():
            comp = wrap(child)
            occurrence = comp.Name2
            try:
                state = call(comp, "GetSuppression2")
                if state not in (2, 3) or comp.IsVirtual:
                    raise ValueError(f"virtual or unresolved component (state {state})")
                source = Path(call(comp, "GetPathName")).resolve(strict=True)
                if not source.is_relative_to(path.parent):
                    raise ValueError("outside assembly directory")
                variant = comp.ReferencedConfiguration
                key = source, variant
                if key not in docs:
                    model = call(comp, "GetModelDoc2")
                    if model is None:
                        raise ValueError("model unavailable")
                    docs[key] = describe(
                        model,
                        source,
                        source.relative_to(path.parent).as_posix(),
                        variant,
                    )
                item = docs[key]
                item["occurrences"].append(
                    dict(name=occurrence, transform=list(comp.Transform2.ArrayData))
                )
                if item["kind"] == "assembly":
                    walk(comp)
            except (
                com.com_error,
                ValueError,
                OSError,
                AttributeError,
                TypeError,
            ) as exc:
                unresolved.append(dict(occurrence=occurrence, reason=str(exc)))

    walk(root)
    total = sum(len(item["occurrences"]) for item in docs.values())
    expected = call(doc, "GetComponentCount", False)
    if total != expected or expected == 0:
        unresolved.append(
            dict(occurrence=None, reason=f"Resolved {total} of {expected} occurrences")
        )
    if (
        app.ActiveDoc is None
        or Path(call(app.ActiveDoc, "GetPathName")).resolve() != path
        or doc.ConfigurationManager.ActiveConfiguration.Name != name
    ):
        raise ValueError("Active assembly changed during scan")
    for item in docs.values():
        item["occurrences"].sort(key=lambda o: o["name"])
    return dict(
        format="cadwork.sw.1",
        assembly=path.name,
        configuration=name,
        revision=call(app, "RevisionNumber"),
        unresolved=unresolved,
        documents=sorted(docs.values(), key=lambda d: (d["file"], d["configuration"])),
    )


def inspect_active(path, pid=None):
    try:
        return scan_active(session(pid), path)
    except (com.com_error, AttributeError) as exc:
        raise RuntimeError(f"SOLIDWORKS scan failed: {exc}") from exc
