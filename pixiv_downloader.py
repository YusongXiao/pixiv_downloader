import sys
import re
import os
import json
import requests
import argparse
import time
import zipfile
import shutil
import subprocess
import tempfile

def load_lines_from_file(filepath):
    """Load non-empty lines from a file."""
    if not os.path.exists(filepath):
        return []
    with open(filepath, 'r', encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip()]

def download_pixiv_images(url, cookie=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Referer": "https://www.pixiv.net/" 
    }
    
    if cookie:
        headers["Cookie"] = cookie
        print("Using provided cookie for authentication.")

    # Extract Artwork ID
    artwork_id = None
    if url.isdigit():
        artwork_id = url
    else:
        artwork_id_match = re.search(r'artworks/(\d+)', url)
        if artwork_id_match:
            artwork_id = artwork_id_match.group(1)
            
    if not artwork_id:
        print(f"Could not extract artwork ID from URL: {url}")
        return

    print(f"Fetching metadata for artwork {artwork_id}...")
    
    # Use Pixiv Ajax API which returns JSON
    api_url = f"https://www.pixiv.net/ajax/illust/{artwork_id}"
    
    try:
        response = requests.get(api_url, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        if data.get("error"):
            print(f"API Error: {data.get('message')}")
            return
            
        body = data.get("body", {})
        illust_type = body.get("illustType", 0)
        title = body.get("title", artwork_id)
        
        print(f"Title: {title}")
        print(f"Illust Type: {illust_type} ({'Ugoira/Animation' if illust_type == 2 else 'Image'})")
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching metadata: {e}")
        return
    except Exception as e:
        print(f"Error parsing metadata: {e}")
        return

    # Create directory
    base_dir = "downloads"
    artwork_dir = os.path.join(base_dir, artwork_id)
    if not os.path.exists(artwork_dir):
        os.makedirs(artwork_dir)

    # Handle Ugoira (Animation) - illustType == 2
    if illust_type == 2:
        download_ugoira(artwork_id, headers, artwork_dir)
    else:
        # Normal image download
        original_url = body.get("urls", {}).get("original")
        page_count = body.get("pageCount", 1)
        
        if not original_url:
            print("Could not find original image URL in API response.")
            return
            
        print(f"Page Count: {page_count}")
        print(f"Original URL Template: {original_url}")
        
        download_images(artwork_id, original_url, page_count, headers, artwork_dir)


def download_ugoira(artwork_id, headers, save_dir):
    """Download Ugoira (animation) artwork as a ZIP file and convert to MP4."""
    print(f"Detected Ugoira animation. Fetching animation metadata...")
    
    ugoira_meta_url = f"https://www.pixiv.net/ajax/illust/{artwork_id}/ugoira_meta"
    
    try:
        response = requests.get(ugoira_meta_url, headers=headers)
        response.raise_for_status()
        meta_data = response.json()
        
        if meta_data.get("error"):
            print(f"Ugoira Meta API Error: {meta_data.get('message')}")
            return
        
        meta_body = meta_data.get("body", {})
        zip_url = meta_body.get("originalSrc")  # High quality ZIP
        if not zip_url:
            zip_url = meta_body.get("src")  # Fallback to regular quality
        
        frames = meta_body.get("frames", [])
        
        if not zip_url:
            print("Could not find Ugoira ZIP URL in metadata.")
            return
        
        print(f"Found {len(frames)} frames")
        
        # Download the ZIP file
        zip_filename = f"{artwork_id}_ugoira.zip"
        zip_save_path = os.path.join(save_dir, zip_filename)
        
        if os.path.exists(zip_save_path):
            print(f"File {zip_filename} already exists. Skipping ZIP download.")
        else:
            print(f"Downloading Ugoira ZIP: {zip_filename}...")
            zip_resp = requests.get(zip_url, headers=headers, stream=True)
            zip_resp.raise_for_status()
            
            with open(zip_save_path, 'wb') as f:
                for chunk in zip_resp.iter_content(8192):
                    f.write(chunk)
            print(f"Saved ZIP to {zip_save_path}")
        
        # Save frame timing data to JSON
        json_filename = f"{artwork_id}_ugoira.json"
        json_save_path = os.path.join(save_dir, json_filename)
        
        with open(json_save_path, 'w', encoding='utf-8') as f:
            json.dump({"frames": frames}, f, indent=2)
        
        print(f"Saved frame data to {json_save_path}")

        # Convert to MP4
        convert_ugoira_to_mp4(zip_save_path, frames, artwork_id, save_dir)
        
        
    except requests.exceptions.RequestException as e:
        print(f"Error fetching Ugoira metadata: {e}")
    except Exception as e:
        print(f"Error processing Ugoira: {e}")

def convert_ugoira_to_mp4(zip_path, frames, artwork_id, save_dir):
    """Convert Ugoira ZIP to MP4 using FFmpeg."""
    print(f"Converting Ugoira to MP4...")
    
    # Check for FFmpeg
    if shutil.which("ffmpeg") is None:
        print("FFmpeg not found. Cannot convert to video.")
        print("Please install FFmpeg and add it to your PATH to enable video conversion.")
        return

    output_filename = f"{artwork_id}.mp4"
    output_path = os.path.join(save_dir, output_filename)
    
    if os.path.exists(output_path):
        print(f"Video {output_filename} already exists. Skipping conversion.")
        return

    # Create a temporary directory for extraction
    with tempfile.TemporaryDirectory() as temp_dir:
        print(f"Extracting frames to temporary directory...")
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
            
        # Create FFmpeg input file (concat demuxer format)
        # file 'path/to/file'
        # duration 0.033
        
        input_txt_path = os.path.join(temp_dir, "input.txt")
        with open(input_txt_path, 'w') as f:
            for frame in frames:
                frame_file = frame['file']
                delay_ms = frame['delay']
                delay_sec = delay_ms / 1000.0
                
                # Use relative path for safety within concat demuxer if possible, 
                # but absolute paths are safer cross-platform with safe=0
                # Here we are in the temp dir context effectively for the paths
                f.write(f"file '{frame_file}'\n")
                f.write(f"duration {delay_sec}\n")
            
            # Repeat the last frame to ensure it's displayed for its duration
            # (FFmpeg concat demuxer quirk: last file's duration might be ignored if not repeated or handled)
            # Actually, standard practice is to just list it.
            # But specific to concat demuxer, the last record handles the duration of the last image.
            # However, some versions stop immediately. Safe bet is often just standard list.
            # Let's stick to the standard list first.
        
        print("Running FFmpeg...")
        # ffmpeg -f concat -safe 0 -i input.txt -vf "pad=ceil(iw/2)*2:ceil(ih/2)*2" -c:v libx264 -pix_fmt yuv420p output.mp4
        cmd = [
            "ffmpeg",
            "-f", "concat",
            "-safe", "0",
            "-i", "input.txt",
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",  # Ensure dimensions are divisible by 2
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-y", # Overwrite output
            os.path.abspath(output_path)
        ]
        
        try:
            # Run FFmpeg from the temp directory so relative paths in input.txt work
            subprocess.run(cmd, cwd=temp_dir, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            print(f"Conversion complete! Video saved to: {output_path}")
        except subprocess.CalledProcessError as e:
            print(f"FFmpeg conversion failed: {e}")
            print(f"FFmpeg stderr: {e.stderr.decode('utf-8', errors='ignore')}")


def download_images(artwork_id, original_url, page_count, headers, save_dir):
    """Download regular image artwork."""
    for page in range(page_count):
        # Construct URL for this page
        # The API gives us the URL for p0. We need to replace p0 with p{page}
        # Example: .../140512008_p0.jpg -> .../140512008_p1.jpg
        
        current_img_url = original_url.replace(f"_p0", f"_p{page}")
        filename = current_img_url.split("/")[-1]
        save_path = os.path.join(save_dir, filename)
        
        if os.path.exists(save_path):
            print(f"File {filename} already exists. Skipping.")
            continue

        print(f"Downloading page {page+1}/{page_count}: {filename}...")
        
        try:
            img_resp = requests.get(current_img_url, headers=headers, stream=True)
            img_resp.raise_for_status()
            
            with open(save_path, 'wb') as f:
                for chunk in img_resp.iter_content(1024):
                    f.write(chunk)
            print(f"Saved to {save_path}")
            
            # Be nice to the server
            time.sleep(0.5)
            
        except requests.exceptions.RequestException as e:
            print(f"Failed to download {current_img_url}: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download Pixiv images and animations.")
    parser.add_argument("url", nargs="?", help="Pixiv Artwork URL or ID. If omitted, reads from list.txt")
    parser.add_argument("--cookie", help="PHPSESSID cookie value (e.g., 'PHPSESSID=...'). Required for R-18/Age-restricted works.", default=None)
    
    args = parser.parse_args()
    
    if args.url:
        targets = [args.url]
    else:
        print("No URL provided. Reading from list.txt...")
        targets = load_lines_from_file("list.txt")
        if not targets:
            print("list.txt is empty or not found. Please provide a URL or populate list.txt.")
            sys.exit(1)

    if args.cookie:
        cookies = [args.cookie]
    else:
        print("No cookie provided. Reading from cookie.txt...")
        cookies = load_lines_from_file("cookie.txt")
        if not cookies:
            print("cookie.txt is empty or not found. Continuing without cookies (may fail for some works).")
            cookies = [None]

    total = len(targets)
    print(f"Found {total} artworks to process.")

    for i, target in enumerate(targets):
        # Rotate cookies
        cookie = cookies[i % len(cookies)]
        
        print(f"\n[{i+1}/{total}] Processing: {target}")
        download_pixiv_images(target, cookie)
