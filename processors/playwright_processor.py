from dpworld_playwright_extractor import extract_dpworld_table


def process_playwright(source):
    return extract_dpworld_table(source["url"])