"""Zero-dependency Bittensor Finney / Testnet Subtensor JSON-RPC & SCALE SelectiveMetagraph decoder."""
from __future__ import annotations

import json
import struct
import urllib.request
from typing import Any

ENDPOINTS = {
    "finney": "https://entrypoint-finney.opentensor.ai:443",
    "testnet": "https://test.finney.opentensor.ai:443",
}

# Exact SelectiveMetagraphIndex mapping from opentensor/subtensor pallets/subtensor/src/rpc_info/metagraph.rs
IDX = {
    "netuid": 0,
    "name": 1,
    "symbol": 2,
    "identity": 3,
    "block": 7,
    "tempo": 8,
    "kappa": 23,
    "min_allowed_weights": 24,
    "max_weights_limit": 25,
    "max_validators": 29,
    "num_uids": 30,
    "max_uids": 31,
    "commit_reveal_weights_enabled": 46,
    "liquid_alpha_enabled": 48,
    "active": 56,
    "validator_permit": 57,
    "emission": 60,
    "dividends": 61,
    "incentives": 62,
    "consensus": 63,
    "trust": 64,
    "alpha_stake": 67,
    "tao_stake": 68,
    "total_stake": 69,
}


class ScaleReader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def read_u8(self) -> int:
        if self.pos >= len(self.data):
            raise ValueError("Truncated SCALE payload")
        v = self.data[self.pos]
        self.pos += 1
        return v

    def read_bool(self) -> bool:
        tag = self.read_u8()
        if tag not in (0, 1):
            raise ValueError("Invalid SCALE boolean tag")
        return tag == 1

    def read_bytes(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise ValueError("Truncated or invalid SCALE length")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def read_compact(self) -> int:
        b0 = self.read_u8()
        mode = b0 & 0x03
        if mode == 0:
            return b0 >> 2
        if mode == 1:
            b1 = self.read_u8()
            return ((b1 << 8) | b0) >> 2
        if mode == 2:
            raw = bytes([b0]) + self.read_bytes(3)
            return struct.unpack("<I", raw)[0] >> 2
        n_bytes = (b0 >> 2) + 4
        return int.from_bytes(self.read_bytes(n_bytes), "little")

    def read_vec_compact(self) -> list[int]:
        n = self.read_compact()
        return [self.read_compact() for _ in range(n)]

    def read_vec_bool(self) -> list[bool]:
        n = self.read_compact()
        return [self.read_bool() for _ in range(n)]

    def read_vec_u8(self) -> bytes:
        n = self.read_compact()
        return self.read_bytes(n)

    def read_string(self) -> str:
        return self.read_vec_u8().decode("utf-8", errors="replace")


def subtensor_rpc(method: str, params: list[Any] | None = None, network: str = "finney", timeout: float = 15.0) -> Any:
    if network not in ENDPOINTS:
        raise ValueError("network must be finney or testnet")
    url = ENDPOINTS[network]
    payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "SubVerify-Bittensor/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.loads(r.read().decode("utf-8"))
    if res.get("error"):
        raise RuntimeError(f"Subtensor RPC {method} error: {res['error']}")
    return res.get("result")


def decode_single_selective_field(raw: bytes, field_index: int, kind: str) -> Any:
    """Decode one selected Option<T> field at `field_index` from a SelectiveMetagraph SCALE payload."""
    r = ScaleReader(raw)
    # Outer SCALE Option<SelectiveMetagraph>: 0x01 = Some, 0x00 = None
    if not r.read_bool():
        return None
    # Field 0 is always Compact<NetUid> (not Option) unless omitted — wait: in SelectiveMetagraph
    # field 0 (netuid) is Compact<u16> always present, then fields 1..76 are Option<T> (0x00=None, 0x01=Some).
    _netuid = r.read_compact()
    if field_index == 0:
        return _netuid
    # Skip Option::None bytes for indices 1 .. field_index-1
    for _ in range(1, field_index):
        tag = r.read_u8()
        if tag != 0:
            raise ValueError(f"Expected None (0x00) before field {field_index}, got {tag:#x} at pos {r.pos-1}")
    present = r.read_bool()
    if not present:
        return None
    if kind == "compact":
        return r.read_compact()
    if kind == "bool":
        return r.read_bool()
    if kind == "vec_compact":
        return r.read_vec_compact()
    if kind == "vec_bool":
        return r.read_vec_bool()
    if kind == "vec_compact_u8_str":
        return bytes(r.read_vec_compact()).decode("utf-8", errors="replace")
    if kind == "identity_name":
        # Option<SubnetIdentityV3> -> outer Some(1), then first field subnet_name: Vec<u8>
        if not r.read_bool():
            return None
        name = r.read_string()
        github = r.read_string()
        contact = r.read_string()
        url = r.read_string()
        return {"subnet_name": name, "github_repo": github, "contact": contact, "url": url}
    raise ValueError(f"Unknown kind: {kind}")


def fetch_chain_status(network: str = "finney") -> dict[str, Any]:
    chain = subtensor_rpc("system_chain", [], network)
    header = subtensor_rpc("chain_getHeader", [], network)
    rt = subtensor_rpc("state_getRuntimeVersion", [], network)
    health = subtensor_rpc("system_health", [], network)
    lock_cost_rao = subtensor_rpc("subnetInfo_getLockCost", [], network)
    all_dyn = bytes(subtensor_rpc("subnetInfo_getAllDynamicInfo", [], network))
    total_subnets = ScaleReader(all_dyn).read_compact()
    return {
        "network": network,
        "endpoint": ENDPOINTS[network],
        "chain": chain,
        "block_number": int(header["number"], 16),
        "block_hash_parent": header.get("parentHash"),
        "spec_name": rt.get("specName"),
        "spec_version": rt.get("specVersion"),
        "peers": health.get("peers"),
        "syncing": health.get("isSyncing"),
        "subnet_lock_cost_tao": round(float(lock_cost_rao) / 1e9, 4),
        "total_active_subnets": total_subnets,
    }


def fetch_live_subnet_metagraph(netuid: int, network: str = "finney") -> dict[str, Any]:
    """Fetch and SCALE-decode real live subnet hyperparameters & per-UID arrays from Finney/Testnet."""
    spec = [
        ("name", IDX["name"], "vec_compact_u8_str"),
        ("identity", IDX["identity"], "identity_name"),
        ("block", IDX["block"], "compact"),
        ("tempo", IDX["tempo"], "compact"),
        ("kappa", IDX["kappa"], "compact"),
        ("min_allowed_weights", IDX["min_allowed_weights"], "compact"),
        ("max_weights_limit", IDX["max_weights_limit"], "compact"),
        ("max_validators", IDX["max_validators"], "compact"),
        ("num_uids", IDX["num_uids"], "compact"),
        ("max_uids", IDX["max_uids"], "compact"),
        ("commit_reveal_weights_enabled", IDX["commit_reveal_weights_enabled"], "bool"),
        ("liquid_alpha_enabled", IDX["liquid_alpha_enabled"], "bool"),
        ("active", IDX["active"], "vec_bool"),
        ("validator_permit", IDX["validator_permit"], "vec_bool"),
        ("emission", IDX["emission"], "vec_compact"),
        ("dividends", IDX["dividends"], "vec_compact"),
        ("incentives", IDX["incentives"], "vec_compact"),
        ("consensus", IDX["consensus"], "vec_compact"),
        ("trust", IDX["trust"], "vec_compact"),
        ("alpha_stake", IDX["alpha_stake"], "vec_compact"),
        ("tao_stake", IDX["tao_stake"], "vec_compact"),
        ("total_stake", IDX["total_stake"], "vec_compact"),
    ]
    out: dict[str, Any] = {"netuid": netuid, "network": network}
    for key, fidx, kind in spec:
        raw = bytes(subtensor_rpc("subnetInfo_getSelectiveMetagraph", [netuid, [fidx]], network))
        out[key] = decode_single_selective_field(raw, fidx, kind)
    # Normalize u16 PerU16 vectors to [0, 1] floats and rao stakes to TAO/Alpha
    out["kappa_norm"] = round((out["kappa"] if out["kappa"] is not None else 32767) / 65535.0, 4)
    out["incentives_norm"] = [v / 65535.0 for v in (out["incentives"] or [])]
    out["dividends_norm"] = [v / 65535.0 for v in (out["dividends"] or [])]
    out["consensus_norm"] = [v / 65535.0 for v in (out["consensus"] or [])]
    out["trust_norm"] = [v / 65535.0 for v in (out["trust"] or [])]
    out["total_stake_tao"] = [v / 1e9 for v in (out["total_stake"] or [])]
    out["emission_tao"] = [v / 1e9 for v in (out["emission"] or [])]
    return out
