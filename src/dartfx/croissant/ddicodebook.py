"""Convert canonical DDI-Codebook metadata (or ``codeBookType``) into MLCommons Croissant."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

import mlcroissant as mlc

from dartfx.croissant.utils import ddi_type_to_croissant_dtype, infer_encoding_format, sanitize_croissant_id


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _coerce_metadata(source: Any) -> Any:
    if hasattr(source, "extract_metadata") and callable(source.extract_metadata):
        return source.extract_metadata()
    return source


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    for candidate in (text, f"{text}-01", f"{text}-01-01"):
        try:
            return datetime.fromisoformat(candidate.replace("Z", "+00:00"))
        except ValueError:
            continue
    return None


def _allocate_vars(
    files: list[Any],
    variables: list[Any],
    selected_files: list[str] | None,
    max_variables: int | None,
) -> tuple[list[Any], list[Any]]:
    if selected_files:
        wanted = {t.strip() for t in selected_files if t and t.strip()}
        matched_files = [f for f in files if _attr(f, "id") in wanted or (_attr(f, "name") in wanted)]
        if not matched_files:
            avail = ", ".join(str(_attr(f, "id")) for f in files) or "(none)"
            raise ValueError(f"Requested file(s) {sorted(wanted)} not found. Available files: {avail}")
        matched_ids = {_attr(f, "id") for f in matched_files}
        filtered_vars = [v for v in variables if any(fid in matched_ids for fid in (_attr(v, "file_ids") or []))]
    else:
        matched_files = list(files)
        filtered_vars = list(variables)

    if max_variables is None or len(filtered_vars) <= max_variables:
        return matched_files, filtered_vars

    file_ids = [str(_attr(f, "id")) for f in matched_files]
    buckets: dict[str, list[Any]] = {fid: [] for fid in file_ids}
    for var in filtered_vars:
        assigned = next((fid for fid in (_attr(var, "file_ids") or []) if fid in buckets), None)
        if assigned is not None:
            buckets[assigned].append(var)

    non_empty = [fid for fid in file_ids if buckets[fid]]
    allocations: dict[str, int] = dict.fromkeys(file_ids, 0)
    budget = max(0, max_variables)
    active = list(non_empty)
    while active and budget > 0:
        share = budget // len(active)
        if share == 0:
            for fid in active:
                if budget == 0:
                    break
                if allocations[fid] < len(buckets[fid]):
                    allocations[fid] += 1
                    budget -= 1
            break
        next_active: list[str] = []
        spent = 0
        for fid in active:
            cap = len(buckets[fid]) - allocations[fid]
            take = min(share, cap)
            allocations[fid] += take
            spent += take
            if allocations[fid] < len(buckets[fid]):
                next_active.append(fid)
        budget -= spent
        active = next_active

    selected_vars: list[Any] = []
    for fid in file_ids:
        take = allocations[fid]
        if take > 0:
            selected_vars.extend(buckets[fid][:take])
    return matched_files, selected_vars


def codebook_to_croissant(
    source: Any,
    include_codes: bool = True,
    max_codes: int = 100,
    files: list[str] | None = None,
    max_variables: int | None = None,
) -> mlc.Metadata:
    """Convert canonical DDI-Codebook metadata (or ``codeBookType``) into ``mlcroissant.Metadata``."""
    meta = _coerce_metadata(source)
    all_files = list(_attr(meta, "files") or [])
    all_vars = list(_attr(meta, "variables") or [])

    if not all_files and not all_vars:
        raise ValueError("Croissant metadata requires tabular file/variable metadata (microdata study).")

    if not all_files and all_vars:
        all_files = [{"id": "F1", "name": f"{_attr(meta, 'id') or 'dataset'}.csv", "media_type": "text/csv"}]

    selected_files, selected_vars = _allocate_vars(all_files, all_vars, files, max_variables)

    context = mlc.Context(is_live_dataset=True)
    ds_id = str(_attr(meta, "id") or "dataset")
    title = str(_attr(meta, "title") or ds_id)
    landing_page = _attr(meta, "landing_page")
    catalog_url = _attr(meta, "catalog_url")
    catalog_name = _attr(meta, "catalog_name")

    # Publishers
    publishers: list[mlc.Organization | mlc.Person] = []
    for prod in list(_attr(meta, "distributors") or []) + list(_attr(meta, "producers") or []):
        p_name = _attr(prod, "name")
        if p_name:
            publishers.append(mlc.Organization(name=p_name, url=_attr(prod, "uri") or catalog_url))
    if not publishers and (provider_org := _attr(meta, "provider_org")):
        if prov_name := _attr(provider_org, "name"):
            publishers.append(mlc.Organization(name=prov_name, url=_attr(provider_org, "uri") or catalog_url))
    if not publishers and catalog_name:
        publishers.append(mlc.Organization(name=catalog_name, url=catalog_url))

    creators: list[mlc.Organization | mlc.Person] = []
    for auth in _attr(meta, "authors") or []:
        if a_name := _attr(auth, "name"):
            creators.append(mlc.Organization(name=a_name))

    lic_list: list[mlc.CreativeWork | str] | None = None
    if lic := (_attr(meta, "license_url") or _attr(meta, "license")):
        lic_list = [str(lic)]

    cite_parts = [p for p in (title, catalog_name, landing_page) if p]
    cite_as = _attr(meta, "citation") or (", ".join(cite_parts) if cite_parts else None)

    # Distributions: one FileObject per selected file
    file_objects: list[mlc.FileObject] = []
    file_id_to_obj_id: dict[str, str] = {}
    for f in selected_files:
        fid = str(_attr(f, "id"))
        fname = str(_attr(f, "name") or f"{fid}.csv")
        obj_id = sanitize_croissant_id(f"file_{fid}_{fname}")
        content_url = _attr(f, "download_url") or landing_page or _attr(meta, "ddi_url") or f"urn:ddi:file:{fid}"
        enc_fmt = infer_encoding_format(fname, _attr(f, "media_type"))
        file_obj = mlc.FileObject(
            ctx=context,
            id=obj_id,
            name=fname,
            description=_attr(f, "description"),
            content_url=str(content_url),
            encoding_formats=[enc_fmt],
        )
        file_objects.append(file_obj)
        file_id_to_obj_id[fid] = obj_id

    # Group selected variables by file
    vars_by_file: dict[str, list[Any]] = {str(_attr(f, "id")): [] for f in selected_files}
    for var in selected_vars:
        assigned = next((fid for fid in (_attr(var, "file_ids") or []) if fid in vars_by_file), None)
        if assigned is None and selected_files:
            assigned = str(_attr(selected_files[0], "id"))
        if assigned is not None:
            vars_by_file[assigned].append(var)

    record_sets: list[mlc.RecordSet] = []
    code_record_sets: list[mlc.RecordSet] = []
    is_multifile = len(selected_files) > 1

    for f in selected_files:
        fid = str(_attr(f, "id"))
        f_vars = vars_by_file.get(fid, [])
        rs_id = sanitize_croissant_id(f"recordset_{fid}" if is_multifile else "default")
        rs_name = str(_attr(f, "name") or fid)
        obj_id = file_id_to_obj_id[fid]

        fields: list[mlc.Field] = []
        for var in f_vars:
            v_name = str(_attr(var, "name") or _attr(var, "id") or "var")
            field_id = sanitize_croissant_id(f"{rs_id}/{v_name}")
            v_desc = _attr(var, "label") or _attr(var, "description") or _attr(var, "question_text")
            dtype = ddi_type_to_croissant_dtype(_attr(var, "data_type"))

            field = mlc.Field(
                ctx=context,
                id=field_id,
                name=v_name,
                description=v_desc,
                data_types=[dtype] if dtype else None,
                source=mlc.Source(file_object=obj_id, extract=mlc.Extract(ctx=context, column=v_name)),
            )

            cats = list(_attr(var, "categories") or [])
            if include_codes and cats:
                code_rs_id = sanitize_croissant_id(f"{rs_id}_{v_name}_codes")
                val_field_id = f"{code_rs_id}/value"
                lbl_field_id = f"{code_rs_id}/label"
                code_fields = [
                    mlc.Field(
                        ctx=context,
                        id=val_field_id,
                        name="value",
                        description="Code value",
                        data_types=[mlc.DataType.TEXT],
                    ),
                    mlc.Field(
                        ctx=context,
                        id=lbl_field_id,
                        name="label",
                        description="Code label",
                        data_types=[mlc.DataType.TEXT],
                    ),
                ]
                records: list[dict[str, Any]] = []
                for cat in cats[:max_codes]:
                    records.append(
                        {
                            val_field_id: str(_attr(cat, "value") or ""),
                            lbl_field_id: str(_attr(cat, "label") or _attr(cat, "value") or ""),
                        }
                    )

                code_rs = mlc.RecordSet(ctx=context, id=code_rs_id, fields=code_fields, data=records)
                if len(cats) <= max_codes:
                    code_rs.description = f"Complete list of {len(cats)} categories for {v_name}."
                else:
                    code_rs.description = f"Partial list ({max_codes} of {len(cats)} categories) for {v_name}."
                code_record_sets.append(code_rs)
                field.references = mlc.Source(id=val_field_id)

            fields.append(field)

        if fields:
            record_sets.append(
                mlc.RecordSet(
                    id=rs_id,
                    name=rs_name,
                    description=_attr(f, "description"),
                    fields=fields,
                )
            )

    if not record_sets:
        raise ValueError("Croissant metadata requires at least one variable/field.")

    metadata = mlc.Metadata(
        ctx=context,
        id=ds_id,
        name=title,
        description=_attr(meta, "abstract"),
        url=landing_page,
        cite_as=cite_as,
        date_modified=_parse_iso_datetime(_attr(meta, "date_modified")),
        date_published=_parse_iso_datetime(_attr(meta, "date_published")),
        license=lic_list,
        publisher=publishers,
        creators=creators,
        version=_attr(meta, "version"),
        distribution=file_objects,  # type: ignore[arg-type]
        record_sets=record_sets + code_record_sets,
    )
    return metadata
