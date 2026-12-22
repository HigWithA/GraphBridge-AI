def prompt(question, mode, evidence):
    style = "Return only the short answer without explanation. If uncertain return UNKNOWN."
    if mode == "M0":
        return f"{style}\nQuestion: {question}"
    facts = "\n".join(f"[{i}] {d['text']}" for i, d in enumerate(evidence, 1))
    return (f"{style} Use only the records below. If incomplete or conflicting, return UNKNOWN. "
            "Copy the exact name without administrative suffix. Append supporting record numbers "
            "like [1][2].\nRecords:\n" + facts + "\nQuestion: " + question)
