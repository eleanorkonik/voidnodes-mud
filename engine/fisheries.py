"""Small shared fish stocks; day growth is derived without changing a read."""

CAPACITY = 8
BREEDERS = 2


def population(resources, day):
    """A stocked managed pond breeds one fish per day, up to its cap."""
    count = resources.get("fish_stock", 0)
    if count < BREEDERS:
        return count
    return min(CAPACITY, count + max(0, day - resources.get("fish_growth_day", day)))


def add_stock(resources, day):
    """Release one breeding pair if both fish fit; no partial release."""
    count = population(resources, day)
    if count + BREEDERS > CAPACITY:
        return False
    resources.update(fish_stock=count + BREEDERS, fish_growth_day=day)
    return True


def can_cast(resources, day, stock=False):
    water = resources.get("fish_water")
    if water not in ("pond", "wild"):
        return "There is no place to fish here."
    if stock and water != "wild":
        return "Catch live fish in a wild pool. Keep your pond fish here."
    if resources.get("fish_cast_day") == day:
        return "The fish are shy now. Try again at dawn."
    if water == "pond" and population(resources, day) <= BREEDERS:
        return "Leave at least two fish to breed. Let the pond grow."
    return None


def finish_cast(resources, day, caught):
    """One real attempt per room/day, shared by all roles. Protect breeders."""
    resources["fish_cast_day"] = day
    if caught and resources.get("fish_water") == "pond":
        count = population(resources, day)
        resources.update(fish_stock=max(BREEDERS, count - 1), fish_growth_day=day)
