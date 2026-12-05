def scholarship_priority(student):
    """Return priority based on minority group."""
    group = student.get("minority_group", "")
    if group == "X":
        return "Priority"
    elif group == "Y":
        return "Standard"
    else:
        # Default or other cases; not specified, but return something reasonable
        return "Standard"
