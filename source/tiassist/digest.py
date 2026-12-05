"""Render extracted state as compact Markdown.

The same text is shown in the web view and handed to the model, so what the
player reads is exactly what the assistant saw.
"""


def _fmt_num(value):
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def _kv(mapping, sep=", "):
    return sep.join(f"{k} {_fmt_num(v)}" for k, v in mapping.items())


def render(state):
    out = []
    add = out.append

    faction = state["faction"]
    add(f"# {faction['name']} — {state['date']}")
    add("")
    meta = [f"day {state['days_in_campaign']} of the campaign",
            f"difficulty {state['difficulty']}",
            f"game {state['game_version']}"]
    if state.get("tutorial_mode"):
        meta.append("tutorial mode on")
    add(" · ".join(meta))
    add("")

    add("## Resources")
    add(f"- Held: {_kv(faction['resources']) or 'none'}")
    add(f"- Annual income: {_kv(faction['income_year']) or 'none'}")
    add(f"- Mission control used: {faction['mission_control_used']}")
    add(f"- Available to recruit: {faction['available_councilors']} councilors, "
        f"{faction['available_orgs']} orgs")
    if faction["fleets"] or faction["habs"]:
        add(f"- In space: {faction['fleets']} fleets, {faction['habs']} hab sectors")
    add("")

    add("## Councilors")
    for c in state["councilors"]:
        place = ", ".join(x for x in (c["location"], c["nation"]) if x)
        add(f"### {c['name']} — {c['type']}")
        add(f"- Attributes: {_kv(c['attributes'])}")
        if c["traits"]:
            add(f"- Traits: {', '.join(c['traits'])}")
        add(f"- Orgs: {', '.join(c['orgs']) if c['orgs'] else 'none'}")
        add(f"- Location: {place or 'unknown'} · status {c['status']} · XP {c['xp']}")
        if c["active_mission"]:
            m = c["active_mission"]
            target = f" on {m['target']}" if m["target"] else ""
            add(f"- Running: {m['mission']}{target}")
        elif c["last_mission"]:
            add(f"- Idle (last mission: {c['last_mission']})")
        else:
            add("- Idle, no mission assigned")
    if not state["councilors"]:
        add("None.")
    add("")

    add("## Control points held")
    if state["control_points"]:
        for p in state["control_points"]:
            priorities = _kv(p["priorities"]) or "no priorities set"
            defended = " · defended" if p["defended"] else ""
            add(f"- {p['label']} ({p['nation']}, {p['seat']}){defended} — {priorities}")
    else:
        add("None yet.")
    add("")

    add("## Nations in play")
    for n in state["nations"]:
        s = n["stats"]
        bits = [f"GDP ${s.get('GDP', 0)}B", f"pop {s.get('population', 0)}M",
                f"unrest {s.get('unrest', 0)}", f"cohesion {s.get('cohesion', 0)}",
                f"democracy {s.get('democracy', 0)}", f"education {s.get('education', 0)}",
                f"miltech {s.get('militaryTechLevel', 0)}"]
        flags = []
        if n["space_program"]:
            flags.append("spaceflight")
        if n["nuclear_program"]:
            flags.append(f"{n['nukes']} nukes")
        if n["at_war"]:
            flags.append("AT WAR")
        add(f"### {n['name']}")
        add(f"- {' · '.join(bits)}")
        add(f"- {n['control_points']} control points — {_kv(n['control_point_holders'])}")
        add(f"- Investment points/month: {n['investment_points_month']}"
            + (f" · {', '.join(flags)}" if flags else ""))
        if n["rivals"]:
            add(f"- Rivals: {', '.join(x for x in n['rivals'] if x)}")
    if not state["nations"]:
        add("None.")
    add("")

    research = state["research"]
    add("## Research")
    add(f"- Finished techs: {', '.join(research['finished_techs']) if research['finished_techs'] else 'none'}")
    if research["techs_in_progress"]:
        add("- Global tech progress:")
        for t in research["techs_in_progress"]:
            add(f"  - {t['tech']}: {t['accumulated']} accumulated, ours {t['our_contribution']}")
    if research["active_projects"]:
        add("- Projects under way:")
        for p in research["active_projects"]:
            mark = " (complete)" if p["completed"] else ""
            add(f"  - slot {p['slot']}: {p['project']} — {p['accumulated']}{mark}")
    add(f"- Projects available: {', '.join(research['available_projects']) or 'none'}")
    if research["recent_projects"]:
        add(f"- Recently finished ({research['finished_projects_count']} total): "
            f"{', '.join(research['recent_projects'])}")
    add("")

    add("## Objectives")
    goals = [o for o in state["objectives"]["unlocked"] if not o["tutorial"]]
    steps = [o for o in state["objectives"]["unlocked"] if o["tutorial"]]
    add(f"- Open: {', '.join(o['name'] for o in goals) or 'none'}")
    if steps:
        add("- Tutorial steps still outstanding:")
        for step in steps:
            how = f" — {step['how']}" if step["how"] else ""
            add(f"  - {step['name']}{how}")
    add(f"- Done: {', '.join(state['objectives']['completed']) or 'none'}")
    add("")

    add("## Earth standings (control points by faction)")
    add(_kv(state["earth_standings"], sep=" · ") or "nobody holds anything yet")
    if state["faction_hate_toward_us"]:
        add(f"Hostility toward us: {_kv(state['faction_hate_toward_us'], sep=' · ')}")
    add("")

    aliens = state["aliens"]
    add("## Aliens")
    add(f"- Known sites: {len(aliens['known_sites'])}")
    for site in aliens["known_sites"][:8]:
        add(f"  - {site['region']} ({site['nation']}), detected {site['detected']}")
    add(f"- Alien events seen: {aliens['alien_events_seen']} · "
        f"their hostility to us: {aliens['alien_hate_of_us']} · "
        f"investigations: {aliens['investigations']}")
    add("")

    world = state["world"]
    add("## World")
    add(f"- CO2 {world['co2_ppm']} ppm · sea level +{world['sea_level_cm']} cm · "
        f"best human miltech {world['best_human_miltech']}")
    if world["nuclear_strikes"] or world["loose_nukes"]:
        add(f"- Nuclear strikes {world['nuclear_strikes']} · loose nukes {world['loose_nukes']}")
    add("")

    add("## Recent events")
    if state["recent_events"]:
        for line in state["recent_events"]:
            add(f"- {line}")
    else:
        add("Nothing logged yet.")

    return "\n".join(out)
