from generate_data import build_dataset
data = build_dataset()

def day_part(hour):
    if hour <= 10:
        return "Morning"
    elif hour <= 15:
        return "Afternoon"
    elif hour <= 20:
        return "Evening"
    else:
        return "Late night"


def segment_stats(rows):
    n = len(rows)
    if n == 0:
        return (0, 0.0, 0.0, 0.0, None)
    compliant = 0
    total = 0
    counts = {}
    for row in rows:
        minutes = row["delivery_minutes"]
        total += minutes
        if minutes <= 10:
            compliant += 1
        counts[minutes] = counts.get(minutes, 0) + 1
    mean = total / n
    squared = 0.0
    for row in rows:
        squared += (row["delivery_minutes"] - mean) ** 2
    std_dev = (squared / n) ** 0.5
    highest = max(counts.values())
    mode = min(value for value in counts if counts[value] == highest)
    return (n, 100.0 * compliant / n, mean, std_dev, mode)


def print_segment_table(title, groups):
    print("\n" + title)
    print("segment | orders | compliance_pct | mean_delivery | std_dev | mode")
    for key in sorted(groups, key=lambda x: x if isinstance(x, (int, float)) else str(x)):
        stats = segment_stats(groups[key])
        print("{} | {} | {:.1f} | {:.2f} | {:.2f} | {}".format(
            key, stats[0], stats[1], stats[2], stats[3], stats[4]))


print("DAY PART BOUNDARIES")
for hour in [6, 10, 11, 15, 16, 20, 21, 23]:
    print("{} -> {}".format(hour, day_part(hour)))
day_mismatches = 0
for order in data["orders"]:
    if order["day_part"] != day_part(order["order_hour"]):
        day_mismatches += 1
print("stored day_part mismatches:", day_mismatches)

clusters_by_id = {c["cluster_id"]: c for c in data["clusters"]}
stores = {}
for store in data["dark_stores"]:
    cluster = clusters_by_id[store["cluster_id"]]
    stores[store["store_id"]] = (store["store_name"], cluster["cluster_name"], cluster["city"])
categories = {c["category_id"]: c["category_name"] for c in data["categories"]}
used_store_ids = set()
for order in data["orders"]:
    used_store_ids.add(order["store_id"])
print("\nSTORES WITH NO ORDERS")
for store_id in stores:
    if store_id not in used_store_ids:
        print("{} | {} | {} | {}".format(store_id, stores[store_id][0],
                                          stores[store_id][1], stores[store_id][2]))
print("total orders loaded:", len(data["orders"]))

all_stats = segment_stats(data["orders"])
print("\nALL-ORDER STATISTICS (n, compliance_pct, mean_delivery, std_dev, mode)")
print((all_stats[0], round(all_stats[1], 1), round(all_stats[2], 2), round(all_stats[3], 2), all_stats[4]))
flag_disagreements = 0
for order in data["orders"]:
    computed = 1 if order["delivery_minutes"] <= 10 else 0
    if computed != order["within_10_min"]:
        flag_disagreements += 1
print("computed compliance flag disagreements:", flag_disagreements)

by_hour = {}
by_cluster = {}
by_category = {}
by_day_part = {}
by_cell = {}
for order in data["orders"]:
    hour = order["order_hour"]
    cluster_name = stores[order["store_id"]][1]
    category_name = categories[order["category_id"]]
    part = day_part(order["order_hour"])
    by_hour.setdefault(hour, []).append(order)
    by_cluster.setdefault(cluster_name, []).append(order)
    by_category.setdefault(category_name, []).append(order)
    by_day_part.setdefault(part, []).append(order)
    by_cell.setdefault((cluster_name, part), []).append(order)

print_segment_table("BY HOUR", by_hour)
eligible_hours = []
for hour, rows in by_hour.items():
    if len(rows) >= 100:
        eligible_hours.append((segment_stats(rows)[1], hour))
eligible_hours.sort()
print("lowest-compliance hour with >=100 orders: {} ({:.1f}%)".format(
    eligible_hours[0][1], eligible_hours[0][0]))
print("highest-compliance hour with >=100 orders: {} ({:.1f}%)".format(
    eligible_hours[-1][1], eligible_hours[-1][0]))
print_segment_table("BY CLUSTER", by_cluster)
print_segment_table("BY CATEGORY", by_category)
print_segment_table("BY DAY PART", by_day_part)

print("\nALL 32 CLUSTER x DAY-PART CELLS")
print("cluster | day_part | orders | compliance_pct | mean_delivery | std_dev | mode | qualifies")
for key in sorted(by_cell):
    stats = segment_stats(by_cell[key])
    print("{} | {} | {} | {:.1f} | {:.2f} | {:.2f} | {} | {}".format(
        key[0], key[1], stats[0], stats[1], stats[2], stats[3], stats[4],
        "yes" if stats[0] >= 100 else "no"))

qualifying = []
nonqualifying = []
for key, rows in by_cell.items():
    entry = (segment_stats(rows)[1], key, rows)
    if len(rows) >= 100:
        qualifying.append(entry)
    else:
        nonqualifying.append(entry)
print("qualifying cells:", len(qualifying))
selected = []
remaining = qualifying[:]
for rank in range(1, 4):
    best = min(remaining, key=lambda item: (item[0], item[1]))
    selected.append(best)
    remaining.remove(best)
print("\nTHREE BOTTLENECK PATTERNS")
for rank, item in enumerate(selected, 1):
    compliance, key, rows = item
    late = 0
    for row in rows:
        if row["delivery_minutes"] > 10:
            late += 1
    print("rank {} | {} | {} | orders {} | compliance {:.1f}% | late_orders {}".format(
        rank, key[0], key[1], len(rows), compliance, late))
worst_nonqual = min(nonqualifying, key=lambda item: (item[0], item[1]))
print("lowest-compliance non-qualifying cell: {} | {} | orders {} | compliance {:.1f}%".format(
    worst_nonqual[1][0], worst_nonqual[1][1], len(worst_nonqual[2]), worst_nonqual[0]))

all_pick = sum(o["pick_minutes"] for o in data["orders"]) / len(data["orders"])
all_ride = sum(o["ride_minutes"] for o in data["orders"]) / len(data["orders"])
print("\nSTAGE AND CATEGORY DIAGNOSIS")
print("network mean pick_minutes: {:.2f}; network mean ride_minutes: {:.2f}".format(all_pick, all_ride))
category_driven_cells = {}
for rank, item in enumerate(selected, 1):
    compliance, key, rows = item
    pick_mean = sum(o["pick_minutes"] for o in rows) / len(rows)
    ride_mean = sum(o["ride_minutes"] for o in rows) / len(rows)
    pick_excess = pick_mean - all_pick
    ride_excess = ride_mean - all_ride
    if pick_excess >= 0.5 and pick_excess > ride_excess:
        stage = "picking"
    elif ride_excess >= 0.5 and ride_excess > pick_excess:
        stage = "riding"
    else:
        stage = "neither"
    print("rank {} | {} / {} | mean_pick {:.2f} (excess {:+.2f}) | mean_ride {:.2f} (excess {:+.2f}) | stage {}".format(
        rank, key[0], key[1], pick_mean, pick_excess, ride_mean, ride_excess, stage))
    cat_groups = {}
    for row in rows:
        cat_groups.setdefault(categories[row["category_id"]], []).append(row)
    driven = False
    qualifying_cats = []
    for cat_name in sorted(cat_groups):
        cat_rows = cat_groups[cat_name]
        if len(cat_rows) >= 20:
            cat_compliance = segment_stats(cat_rows)[1]
            gap = compliance - cat_compliance
            print("  category {} | orders {} | compliance {:.1f}% | gap {:.1f} pp".format(
                cat_name, len(cat_rows), cat_compliance, gap))
            if gap >= 20.0:
                driven = True
                qualifying_cats.append((cat_name, cat_rows))
    category_driven_cells[key] = driven
    print("  category-driven: {}".format("yes" if driven else "no"))
    for cat_name, cat_rows in qualifying_cats:
        other_rows = [r for r in rows if categories[r["category_id"]] != cat_name]
        cat_pick = sum(r["pick_minutes"] for r in cat_rows) / len(cat_rows)
        other_pick = sum(r["pick_minutes"] for r in other_rows) / len(other_rows) if other_rows else 0
        print("  category pick comparison: {} mean_pick {:.2f}; other cell orders mean_pick {:.2f}".format(
            cat_name, cat_pick, other_pick))

print("\nCITY WEEKLY FALL: ALL ORDERS AND OUTSIDE THREE BOTTLENECK CELLS")
selected_keys = set(item[1] for item in selected)
for city in ["Bengaluru", "Mumbai"]:
    for scope in ["all", "outside bottlenecks"]:
        early = []
        late = []
        for order in data["orders"]:
            cluster_name = stores[order["store_id"]][1]
            order_city = stores[order["store_id"]][2]
            if order_city != city:
                continue
            if scope == "outside bottlenecks" and (cluster_name, day_part(order["order_hour"])) in selected_keys:
                continue
            if order["order_week"] in [1, 2]:
                early.append(order)
            elif order["order_week"] in [7, 8]:
                late.append(order)
        early_comp = segment_stats(early)[1]
        late_comp = segment_stats(late)[1]
        print("{} | {} | weeks1-2 n={} compliance={:.1f}% | weeks7-8 n={} compliance={:.1f}% | fall={:.1f} pp".format(
            city, scope, len(early), early_comp, len(late), late_comp, early_comp-late_comp))

print("\nD1-H2 FRESH PRODUCE VS OTHER CATEGORIES OUTSIDE KORAMANGALA-HSR AFTERNOON")
h2_groups = {"Fresh Produce": [], "All other categories": []}
for order in data["orders"]:
    cluster_name = stores[order["store_id"]][1]
    if cluster_name == "Koramangala-HSR" and day_part(order["order_hour"]) == "Afternoon":
        continue
    name = categories[order["category_id"]]
    h2_groups["Fresh Produce" if name == "Fresh Produce" else "All other categories"].append(order)
for name in ["Fresh Produce", "All other categories"]:
    rows = h2_groups[name]
    print("{} | orders {} | compliance {:.1f}%".format(name, len(rows), segment_stats(rows)[1]))
