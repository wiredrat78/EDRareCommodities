import requests
import json
import os.path
import math
from pprint import pprint as pp

import pandas as pd
import numpy as np
from scipy.spatial import distance_matrix, distance


COMMODITIES_FILE = os.path.join(os.path.dirname(__file__), "commodities", "commodities.json")
MARKETS_FILE = os.path.join(os.path.dirname(__file__), "commodities", "markets.json")
CURRENT_LOCATION = {"systemX": -81.31, "systemY": -2.63, "systemZ": 181.72}
SHIP_JUMP_RANGE = 30.0
SHIP_MAX_CARGO = 350

def get_market_data(market_id):
    url = f"https://api.ardent-insight.com/v2/market/{market_id}"
    response = requests.get(url)
    if response.status_code == 200:
        return response.json()
    else:
        return {"error": "Failed to retrieve market data"}

def get_commodity_exports(commodity_name: str, 
                          fleetCarriers: bool = False, 
                          maxDaysAgo: int = None,
                          minVolume: int = None,
                          maxPrice: int = None
                        ):
    params = {
        "fleetCarriers": fleetCarriers,
        "maxDaysAgo": maxDaysAgo,
        "minVolume": minVolume,
        "maxPrice": maxPrice
    }

    _params = {k: v for k, v in params.items() if v is not None}


    url = f"https://api.ardent-insight.com/v2/commodity/name/{commodity_name}/exports"
    response = requests.get(url, params=_params)
    if response.status_code == 200:
        return response.json()
    else:
        return {"error": "Failed to retrieve commodity export market data"}

def get_commodities_from_file(commodities_file: str):
    with open(commodities_file, "r") as file:
        return json.load(file)

def get_markets_from_file(markets_file: str):
    with open(markets_file, "r") as file:
        return json.load(file)

def get_system_distance(systemA: dict, systemB: dict) -> float:
    # Calculate the distance between two systems based on their coordinates
    return math.hypot(
        systemB["systemX"] - systemA["systemX"],
        systemB["systemY"] - systemA["systemY"],
        systemB["systemZ"] - systemA["systemZ"]
    )


def get_commodities_market_data(commodities: list):
    market_data = []
    for commodity in commodities:
        if not commodity.get('rare', False):
            continue

        market = get_commodity_exports(commodity['commodityName'])
        market_data.extend(market)

    return market_data

if __name__ == "__main__":
    commodities = get_commodities_from_file(COMMODITIES_FILE)
    markets = get_markets_from_file(MARKETS_FILE)

    appropriate_markets = [market for market in markets if get_system_distance(CURRENT_LOCATION, market) > 200 
                           and market.get('stock', 0) > 20
                           and market.get('distanceToArrival', 0) < 5000]
    # pp(appropriate_markets)

    sites =  [(CURRENT_LOCATION["systemX"], CURRENT_LOCATION["systemY"], CURRENT_LOCATION["systemZ"]), 
              *[(market['systemX'], market['systemY'], market['systemZ']) 
                    for market in appropriate_markets]]
    #pp(sites)

    distance_matrix = pd.DataFrame(distance.cdist(sites, sites, 'euclidean')) / SHIP_JUMP_RANGE
    distance_matrix = distance_matrix.apply(np.ceil).astype(int)
    # pp(distance_matrix)

    closest_idx = 0
    nodes = [
        {"idx": closest_idx,
         "dist": 0,
         "load": 0}
    ]

    path_length = 0
    total_load = 0

    for _ in range(len(sites) - 1):
        # Find the next closest site
        closest_dist = distance_matrix.loc[closest_idx, ~distance_matrix.index.isin([n["idx"] for n in nodes])].min()
        closest_idx = distance_matrix.loc[closest_idx, ~distance_matrix.index.isin([n["idx"] for n in nodes])].idxmin()
        market_stock = appropriate_markets[closest_idx - 1].get('stock', 0)
        nodes.append({
            "idx": closest_idx,
            "dist": closest_dist,
            "market": appropriate_markets[closest_idx - 1],
        })

        path_length += closest_dist
        total_load += market_stock

        if total_load > SHIP_MAX_CARGO:
            break

    nodes.reverse()


    print(f"Current Location: Alpha Scuti\nShip Max Jump: {SHIP_JUMP_RANGE}\nMax Cargo: {SHIP_MAX_CARGO}\n")
    market = nodes[0]["market"]
    destination = f"{market['stationName']}/{market['systemName']}"
    print(f"  start: buy {market['stock']} {market['commodityName']} from market '{destination}'")
    for idx in range(len(nodes[1:-1])):
        market = nodes[idx+1]["market"]
        destination = f"{market['stationName']}/{market['systemName']}"
        print(f"{nodes[idx]['dist']} jumps: buy {market['stock']} {market['commodityName']} from market '{destination}'")
    
    destination = "Alpha Scuti"
    print(f"{nodes[-2]['dist']} jumps: deliver at {destination}")

    print(f"Total path length: {path_length} jumps")
    print(f"Total cargo load: {total_load} tons")
