"""Plain-language text for the coded API behavior items.

The codebook of the source study (seed/items.csv) codes each item with a
subtype, a harm level, a detectability level, and the way bibliofabric
handles it. These tables turn those codes into sentences a reader
without a programming background can follow.
"""

#: What each kind of behavior means for the person who asked.
SUBTYPES: dict[str, str] = {
    "clamp": "The API sends fewer records per page than you asked for and does not say so.",
    "window": "Records past a certain depth in the results cannot be reached.",
    "wrap": "A deep page starts again with records you already received.",
    "repeat": "Pages repeat records from earlier pages.",
    "skip": "Records go missing between one page and the next.",
    "cap": "The API stops at a fixed number of results, and there is no way to get the rest.",
    "ignored_param": "The API ignores a parameter it does not know, often a misspelt one, "
    "and answers as if you had not sent it.",
    "ignored_filter": "The API ignores a filter or sort order that it documents.",
    "false_empty": "The API says there are no results when there are.",
    "wrong_match": "The API returns other records than the ones the query asks for.",
    "invalid_accepted": "The API accepts a value it cannot read instead of rejecting it.",
    "truncated": "Values in the records are cut short.",
    "normalized": "The API changes values, for example their spelling or format.",
    "stale": "The API serves values that are out of date.",
    "inconsistent": "The same fact has different values in different places of the API.",
    "error_in_200": "The API reports an error inside a success answer, "
    "so a script that checks only the status sees success.",
    "empty_for_missing": "A record that does not exist comes back as an empty success answer "
    "instead of a not found error.",
    "html_error": "The API sends a web page instead of data when something goes wrong.",
    "wrong_status": "The API answers with a status code that does not match what happened.",
    "field_missing": "A field that the documentation promises is missing from the answer.",
    "field_extra": "The answer holds fields that the documentation does not describe.",
    "type_mismatch": "A field holds another kind of value than the documentation says, "
    "for example text where a number is documented.",
    "name_mismatch": "A field has another name in the answer than in the documentation.",
    "spec_stale": "The API description is out of date compared with what the API sends.",
    "unversioned_change": "The API changed its behavior without a new version or a notice.",
    "retired_route": "An address of the API stopped working.",
    "scheduled_retirement": "An address of the API is announced to stop working.",
    "undocumented_removal": "Something was removed from the API without notice.",
    "no_quota_headers": "The API does not tell you how many requests you may still make.",
    "undocumented_limit": "The API has a limit that its documentation does not mention.",
    "bot_wall": "The API blocks scripts with a check meant for web browsers.",
    "key_gated_field": "Some fields come only when you send an API key.",
    "metering": "The API counts your use in a way that is hard to follow.",
}

#: Why the behavior matters, by harm level.
HARM: dict[str, tuple[str, str]] = {
    "H1": (
        "Wrong data",
        "You get wrong or incomplete data, and nothing stops you from storing or "
        "counting it as correct.",
    ),
    "H2": (
        "Stops a pipeline",
        "A harvest or script stops, or needs a code change before it works again.",
    ),
    "H3": (
        "Extra work",
        "No data is wrong, but you spend extra time to understand or work around it.",
    ),
}

#: How a user of the API would notice, by detectability level.
DETECTABILITY: dict[str, str] = {
    "D0": "The API answers with an error status, so a script that checks the status notices.",
    "D1": "The status says success. Only a check of the answer itself shows the problem.",
    "D2": "Nothing in a single answer shows the problem. You notice only by comparing "
    "answers or by counting records yourself.",
}

#: How bibliofabric, the Python client the evidence comes from, handles it.
HANDLING: dict[str, str] = {
    "guarded": "bibliofabric raises a clear error instead of returning the wrong data.",
    "coerced": "bibliofabric corrects the answer, for example by converting a value to the "
    "documented type.",
    "none": "bibliofabric passes the answer on unchanged.",
    "documented_only": "bibliofabric documents the behavior. Its code does not change it.",
    "unwrapped": "bibliofabric removes the extra layer so you get the documented shape.",
    "deduplicated": "bibliofabric removes the duplicate records.",
}

#: Whether the provider documents the behavior.
DOCUMENTED: dict[str, str] = {
    "yes": "Yes, the provider documents this behavior.",
    "partial": "Partly. The provider mentions it, but the documentation leaves out details.",
    "no": "No, the provider's documentation does not mention it.",
}
