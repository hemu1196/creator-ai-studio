import os
import re
import ipaddress
import socket
import urllib.parse
from pathlib import Path
from typing import Dict, Any, Tuple
import httpx

from app.config import VIDEOS_DIR, MAX_UPLOAD_SIZE_BYTES
from app.services.video_engine import ffprobe_metadata

# SSRF Protection: Private & loopback IP blocks
PRIVATE_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
]

YOUTUBE_DOMAINS = ["youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"]

def is_private_host(hostname: str) -> bool:
    """Resolve hostname and check against private/loopback CIDRs to prevent SSRF."""
    try:
        addrinfo = socket.getaddrinfo(hostname, None)
        for family, _, _, _, sockaddr in addrinfo:
            ip_str = sockaddr[0]
            ip_obj = ipaddress.ip_address(ip_str)
            for net in PRIVATE_NETWORKS:
                if ip_obj in net:
                    return True
        return False
    except Exception:
        # If hostname cannot be resolved, reject safely
        return True

def validate_remote_url(url_str: str) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Validates protocol, SSRF safety, and identifies media provider.
    Returns (is_valid, error_msg, provider_info).
    """
    parsed = urllib.parse.urlparse(url_str)
    if parsed.scheme.lower() != "https":
        return False, "Only secure HTTPS URLs are permitted.", {}

    hostname = parsed.hostname
    if not hostname:
        return False, "Invalid URL host.", {}

    if is_private_host(hostname):
        return False, "Access to private or internal network resources is restricted (SSRF Protection).", {}

    # Check for YouTube
    if any(hostname == yd or hostname.endswith("." + yd) for yd in YOUTUBE_DOMAINS):
        return True, "", {"provider": "youtube", "hostname": hostname}

    # Direct media URL
    return True, "", {"provider": "direct_media", "hostname": hostname}

async def fetch_youtube_oembed(url_str: str) -> Dict[str, Any]:
    """Fetch authorized oEmbed metadata from YouTube API."""
    oembed_url = f"https://www.youtube.com/oembed?url={urllib.parse.quote(url_str)}&format=json"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(oembed_url)
            if res.status_code == 200:
                return res.json()
    except httpx.HTTPError:
        pass  # Metadata is optional; never substitute an unauthorized downloader.
    return {}

async def download_authorized_media_url(url_str: str, project_id: str) -> str:
    """
    Downloads direct authorized media stream with size limits, timeouts, and validation.
    """
    is_valid, err, prov = validate_remote_url(url_str)
    if not is_valid:
        raise ValueError(err)

    if prov.get("provider") == "youtube":
        raise ValueError(
            "Direct downloading from YouTube without owner credentials is not supported. "
            "Please download your video file from YouTube Studio and upload it directly."
        )

    ext = Path(urllib.parse.urlparse(url_str).path).suffix.lower()
    if ext not in [".mp4", ".mov", ".mkv", ".webm", ".m4v"]:
        ext = ".mp4"

    dest_path = VIDEOS_DIR / f"{project_id}{ext}"

    async with httpx.AsyncClient(follow_redirects=True, timeout=httpx.Timeout(connect=15.0, read=60.0, write=30.0, pool=30.0)) as client:
        # Check headers first
        head = await client.head(url_str)
        content_length = head.headers.get("content-length")
        if content_length and int(content_length) > MAX_UPLOAD_SIZE_BYTES:
            raise ValueError("Remote file exceeds the 2GB size limit.")

        total_bytes = 0
        async with client.stream("GET", url_str) as response:
            if response.status_code != 200:
                raise ValueError(f"Remote server responded with HTTP {response.status_code}")

            with open(dest_path, "wb") as f:
                async for chunk in response.aiter_bytes(chunk_size=1024 * 1024):
                    total_bytes += len(chunk)
                    if total_bytes > MAX_UPLOAD_SIZE_BYTES:
                        dest_path.unlink(missing_ok=True)
                        raise ValueError("Remote stream exceeded maximum allowed size (2GB).")
                    f.write(chunk)

    # Validate downloaded media with ffprobe
    try:
        ffprobe_metadata(str(dest_path))
    except Exception as e:
        dest_path.unlink(missing_ok=True)
        raise ValueError(f"Downloaded media stream is invalid or corrupted: {e}")

    return str(dest_path)
