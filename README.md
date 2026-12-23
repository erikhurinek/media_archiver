# Video and Image Archive Tool

A command-line tool for recursively compressing (re-encoding) videos and images, preserving directory structure.

## Dependencies
The following tools must be installed and available via the system's PATH.
 - [FFmpeg](https://www.ffmpeg.org/), for endcoding and decoding.
 - [ffprobe](https://ffmpeg.org/ffprobe.html), for extracting video metadata, and should be available with FFmpeg.
 - [ExifTool](https://exiftool.org/), for extracting metadata from images.
 - [libjxl](https://github.com/libjxl/libjxl), for JPEG-XL. The `cjxl` command should be available.

## Example Usage
Consider the example directory structure:
```
media_archiver/
├── input_dir/                     # Input media directory
│   ├── image0.jpg                 # A JPEG image
│   ├── image1.png                 # A PNG image
│   ├── image2.avif                # An AVIF image
│   ├── not_media.txt              # Non-media file to be ignored
│   ├── originally_h264_video.mkv  # An MP4 file encoded with H264
│   └── originally_av1_video.mp4   # An MP4 file encoded with AV1
└── archive                        # Application binary (or main.py)
```
With the following command inside a [virtual environment](https://docs.python.org/3/library/venv.html),
```bash
uv run archive.py input_dir output_dir
```
The result will look like this:
```
media_archiver/
├── input_dir/                     # Original input directory
├── output_dir/                    # New output has been created
│   ├── image0.jxl                 # JPEG converted to JPEG-XL
│   ├── image1.jxl                 # PNG also converted to JPEG-XL
│   ├── image2.avif                # AVIF not modified
│   ├── originally_h264_video.mkv  # H264 re-encoded and remuxed to MKV
│   └── originally_av1_video.mkv   # AV1 not re-encoded, but remuxed to MKV
├── logs/                          # Logs dir
│   ├── debug.log                  # Verbose outputs
│   ├── error.log                  # Failed/skipped files
│   └── success.log                # Successfully archived files
├── main.py                        # Application binary (or main.py)
└── config.toml                    # Configuration file, created if not found
```
A configuration file, `config.toml` will be created in the same project directory or the same directory as the executable.

## Releases
Windows, Linux, and MacOS executables should be available under [releases](./releases).
Only Linux has been tested.

## Detailed Documentation

```
usage: archive.py [-h] [--idname] [--idstart IDSTART] [--idformat {dec,hex}] [--workers WORKERS] [--accel {none,nvidia,amd,intel}] input_dir output_dir

Archive videos (H265/AV1+Opus/MKV) and images (JPEG-XL).

positional arguments:
  input_dir                        Source directory root
  output_dir                       Destination directory root, auto-created

options:
  -h, --help                       Show this help message and exit
  --id-start ID_START              Starting ID for file naming.
  --id-resume                      Resume ID from last processed file, using `last.json` in `logs/`.
  --id-format {dec,hex}            Format for file IDs.
  --id-length ID_LENGTH            Padding length for file IDs.
  --workers WORKERS                Number of worker threads for processing.
  --accel {none,nvidia,amd,intel}  Hardware acceleration option to use.
  --trim-black                     Trim black frames from the start and end of videos.
  --no-image                       Skip image processing.
  --no-video                       Skip video processing.
  --no-exiftool-metadata           Skip metadata processing via exiftool.
  -v, --version                    Show program version and exit.
```

### Configuration
A `config.toml` file will be created in the project root directory or the executable directory if an existing configuration is not found.

### Passthrough Codecs
For video files, a video stream with the H265 or AV1 codec will be copied, unless the `--trim-black` flag is provided and black frames are detected.
Otherwise, it will be re-encoded to H265.
Similarly, all audio streams besides OPUS will be re-encoded.  
Vide files will always be remuxed to Matroska.

All images besides JPEG-XL and AVIF will be re-formatted to JPEG-XL and their extension changed.
JPEG-XL images will be copied.
AVIF images will be copied and will retain their `avif` extension.

### Path Mirroring
When archiving files, their path relative to `input_dir` is preserved and recreated in `output_dir`. 
The `output_dir` will be created if it does not exist.

### File Renaming
Note that for all media files except AVIF, the original extension will be replaced with `mkv` or `jxl`.  
The `--idname` flag can be used to replace the original filename with a zero-indexed counter.
The format of the counter can switched from decimal to hexadecimal using `--idformat`.  
The `--idstart` flag will imply `--idname`, but begin from a specified value.
The format of the value read by `--idstart` is the same as that specified by `--idformat`.
The `--idout` flag will output the current format and successor to the final id to `resume.txt`.
This can be used to resume ids with `--idresume`, which will also imply `--idname` and specify `--idformat`.

### Workers
Multiple workers can process files in parallel using the `--workers` flag.
Their progress will be shown individually through progress bars.
The number of workers is limited to the number of cores on the system.

### Hardware Acceleration
When available, hardware acceleration should noticeably speed up processing, and can be controlled with `--accel`.
Remember to check `error.log` for support issues.

### Trimming Black Frames
The application will detect and remove black frames from the start and end of the video when the `--trimblack` flag is provided.
If an AV1 video is detected to have black frames, it will be re-encoded to H265, which can increase the file size.

### Non-media Files
Any files that are not videos or images will be ignored and logged in `error.log`.
The extensions that are considered files are set in `config.toml`.

### Logs
The script will also produce three log files in the `logs/` directory in the project root or executable directory.
These will be appended to on subsequent re-runs of the script.
 1. `compress.log` stores a verbose log of any errors and external tool outputs.
 2. `success.log` tracks which files were compressed or copied.
 3. `error.log` tracks which files were not compressed or copied.

