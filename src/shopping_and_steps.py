import math


def build_shopping_list(garment_type: str, measurements: dict, construction: dict) -> list[dict]:
    waist = float(measurements.get("waist_cm", 70.0))
    hip = float(measurements.get("hip_cm", 90.0))
    bust = float(measurements.get("bust_cm", 75.0))
    length = float(measurements.get("skirt_length_cm", 55.0))
    panels = max(int(construction.get("panel_count", 4)), 1)
    sa_cm = float(construction.get("seam_allowance_cm", 1.5))
    puff = float(measurements.get("puff_factor", 1.35))

    roll_width_cm = 145.0
    sa_buffer_m = (sa_cm * 2.0) / 100.0

    if garment_type == "fitted_blazer":
        jacket_len_cm = max(length, 58.0)
        yardage_m = round((jacket_len_cm * 2.6) / 100.0 + sa_buffer_m, 2)
        lining_m = round(yardage_m * 0.85, 2)
        interfacing_m = round((jacket_len_cm * 1.2) / 100.0, 2)

        return [
            {"item": "Self fabric (suiting wool/crepe/twill)", "qty": f"{yardage_m} m", "notes": "145 cm width, waist-shaping panels"},
            {"item": "Lining fabric (cupro/acetate/bemberg)", "qty": f"{lining_m} m", "notes": "Body + sleeves"},
            {"item": "Fusible woven interfacing (hair canvas/chest piece)", "qty": f"{interfacing_m} m", "notes": "Front lapels, collar & facings"},
            {"item": "Shoulder pads + sleeve heads", "qty": "1 pair each", "notes": "Structured silhouette"},
            {"item": "Buttons & thread", "qty": "2-4 pcs / 2 spools", "notes": "Color-matched"},
        ]

    if garment_type == "corset_panel":
        height_cm = max(length, 24.0)
        seg_w = max(bust, waist, hip) / panels + sa_cm * 2.0
        cols_per_roll = max(int(roll_width_cm // max(seg_w, 1.0)), 1)
        rows_needed = math.ceil(panels / cols_per_roll)
        yardage_m = round((rows_needed * (height_cm + 10.0)) / 100.0 + sa_buffer_m, 2)
        bones_count = panels * 2 + 2

        return [
            {"item": "Self fabric (structured cotton/brocade/satin)", "qty": f"{yardage_m} m", "notes": "145 cm width, check nap/grain"},
            {"item": "Lining / coutil or heavy buckram", "qty": f"{yardage_m} m", "notes": "Stabilizes every panel"},
            {"item": "Spiral/flat corset boning + casing", "qty": f"{bones_count} channels", "notes": "Includes center/seam channels"},
            {"item": "Busk or heavy separating zipper", "qty": "1 pc", "notes": "Matching corset length"},
            {"item": "Polyester/cotton thread", "qty": "2 spools", "notes": "Topstitching & seams"},
        ]

    if garment_type == "balloon_skirt":
        hem_width_cm = (hip * puff) / panels + sa_cm * 4.0
        cols_per_roll = max(int(roll_width_cm // max(hem_width_cm, 1.0)), 1)
        rows_needed = math.ceil(panels / cols_per_roll)
        yardage_m = round((rows_needed * (length + 14.0)) / 100.0 + sa_buffer_m, 2)
        lining_m = round(max(yardage_m * 0.85, (length + 10.0) / 100.0), 2)

        return [
            {"item": "Self fabric (taffeta/poplin/lightweight weave)", "qty": f"{yardage_m} m", "notes": f"Puff ratio {puff}x"},
            {"item": "Lining fabric (slip/voile)", "qty": f"{lining_m} m", "notes": "Pulls hem inward for balloon shape"},
            {"item": "Soft elastic or waistband interfacing", "qty": f"{round(waist / 100.0 + 0.15, 2)} m", "notes": "Waist stability"},
            {"item": "Invisible zipper", "qty": "1 pc (22-25 cm)", "notes": "Side or center-back closure"},
            {"item": "Thread", "qty": "1-2 spools", "notes": "Color-matched"},
        ]

    radius_cm = (waist / (2.0 * math.pi)) + length + sa_cm * 2.0
    diameter_m = round((radius_cm * 2.0) / 100.0 + 0.25, 2)
    yardage_m = max(diameter_m, 1.2)
    lining_m = round(yardage_m * 0.9, 2)

    return [
        {"item": "Self fabric (drape weave)", "qty": f"{yardage_m} m", "notes": "145 cm width, bias-friendly"},
        {"item": "Lining fabric", "qty": f"{lining_m} m", "notes": "Optional full lining"},
        {"item": "Fusible stay tape (clear/woven)", "qty": f"{round(waist / 100.0 + 0.2, 2)} m", "notes": "Prevents waist stretch"},
        {"item": "Invisible zipper", "qty": "1 pc (20-25 cm)", "notes": "Closure"},
        {"item": "Thread", "qty": "1-2 spools", "notes": "Color-matched"},
    ]


def build_sewing_steps(garment_type: str, measurements: dict, construction: dict) -> list[dict]:
    sa = construction.get("seam_allowance_cm", 1.5)
    panels = construction.get("panel_count", 4)

    if garment_type == "fitted_blazer":
        return [
            {"step": 1, "title": "Cut & Fuse", "detail": f"Cut {panels} outer panels, lining, and collar/facing pieces with {sa} cm SA; fuse interfacing.", "press": "Steam-press flat and cool on board.", "pitfall": "Fusing past the fold line of lapels."},
            {"step": 2, "title": "Waist Suppression & Seams", "detail": "Sew princess/side panels to shape the waist and clip curves at armscye.", "press": "Press seams open over tailor's ham.", "pitfall": "Pinching waist darts unevenly left vs right."},
            {"step": 3, "title": "Collar & Lapels", "detail": "Join upper/under collar and attach facing to front edges; understitch cleanly.", "press": "Roll seam slightly to underside.", "pitfall": "Asymmetric lapel roll."},
            {"step": 4, "title": "Sleeves & Pads", "detail": "Ease sleeve heads into armholes, tack shoulder pads and sleeve heads.", "press": "Steam sleeve cap without creasing crown.", "pitfall": "Puckers at crown of sleeve."},
            {"step": 5, "title": "Lining & Hem", "detail": "Bag or slip-stitch lining to hem and cuffs, then complete buttonholes.", "press": "Final press with press cloth.", "pitfall": "Lining pulling hem upward."},
        ]

    if garment_type == "corset_panel":
        return [
            {"step": 1, "title": "Cut & Fuse", "detail": f"Cut {panels} self and lining panels with {sa} cm SA; fuse interlining on structural pieces.", "press": "Steam-press flat; cool before moving.", "pitfall": "Stretching curved princess seams while cutting."},
            {"step": 2, "title": "Assemble Panels", "detail": "Sew panels in matching pairs from waist outward, clipping curves cleanly.", "press": "Press seams open over ham.", "pitfall": "Puckering at bust/waist transition."},
            {"step": 3, "title": "Boning Channels", "detail": "Stitch boning casings along seam allowances and insert trimmed bones.", "press": "Avoid melting synthetic boning.", "pitfall": "Leaving sharp bone ends near top edge."},
            {"step": 4, "title": "Lining & Closure", "detail": "Join outer shell and lining at top edge, understitch, and install zipper/busk.", "press": "Light steam on edge tape.", "pitfall": "Twisted closure alignment."},
            {"step": 5, "title": "Bottom Finish", "detail": "Turn bottom SA, enclose bone tips, and topstitch cleanly.", "press": "Final check on dress form.", "pitfall": "Uneven hem height."},
        ]

    if garment_type == "balloon_skirt":
        return [
            {"step": 1, "title": "Cut Shell & Lining", "detail": f"Cut {panels} outer panels and {panels} lining panels with {sa} cm SA.", "press": "Press flat before marking notches.", "pitfall": "Forgetting hem gather notches."},
            {"step": 2, "title": "Join Panels", "detail": "Sew outer panels and lining panels separately, leaving zipper opening free.", "press": "Press seams open or to one side.", "pitfall": "Mixing up outer and lining sides."},
            {"step": 3, "title": "Create Balloon Hem", "detail": "Run two basting rows along outer hem, gather to match lining hem, and baste together.", "press": "Gentle steam only.", "pitfall": "Uneven puff distribution."},
            {"step": 4, "title": "Waistband & Zipper", "detail": "Attach waistband/facing and insert invisible zipper cleanly.", "press": "Press waistband crisp.", "pitfall": "Catching lining in zipper teeth."},
            {"step": 5, "title": "Hang & Final Steam", "detail": "Hang for several hours to settle puff volume, then spot-press.", "press": "Light steam.", "pitfall": "Flattening the balloon volume with heavy iron."},
        ]

    return [
        {"step": 1, "title": "Cut & Mark", "detail": f"Cut {panels} panels with {sa} cm SA and transfer grainline/notches.", "press": "Press flat before cutting.", "pitfall": "Drifting off grain."},
        {"step": 2, "title": "Staystitch Waist", "detail": "Staystitch inside waist SA before joining seams.", "press": "None.", "pitfall": "Stretching bias waist."},
        {"step": 3, "title": "Join & Closure", "detail": "Sew seams matching notches; leave closure opening.", "press": "Press seams open.", "pitfall": "Twisting bias seams."},
        {"step": 4, "title": "Lining Finish", "detail": "Join lining and attach at waist with understitching.", "press": "Light steam.", "pitfall": "Lining peeking out."},
        {"step": 5, "title": "Hemming", "detail": "Hang overnight so bias drops, level hem, and finish.", "press": "Final steam.", "pitfall": "Hemming immediately."},
    ]
