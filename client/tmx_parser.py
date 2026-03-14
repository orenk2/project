"""
Client-side TMX Parser
Handles all map parsing locally - no server needed for map data
"""
import xml.etree.ElementTree as ET
import base64
import zlib
import struct
import os


class ClientTMXParser:
    def __init__(self, tmx_path):
        self.tmx_path = tmx_path
        self.base_dir = os.path.dirname(os.path.abspath(tmx_path))

        # Parse TMX
        tree = ET.parse(tmx_path)
        root = tree.getroot()

        self.map_width = int(root.get('width'))
        self.map_height = int(root.get('height'))
        self.tile_width = int(root.get('tilewidth'))
        self.tile_height = int(root.get('tileheight'))

        # Load tilesets
        self.tilesets = {}
        for tileset in root.findall('tileset'):
            self._load_tileset(tileset)

        # Load layers
        self.layers = {}
        for layer in root.findall('layer'):
            layer_name = layer.get('name')
            self.layers[layer_name] = self._parse_layer(layer)

        print(f"[TMX] Loaded map: {self.map_width}x{self.map_height} tiles")
        print(f"[TMX] Layers: {list(self.layers.keys())}")
        print(f"[TMX] Tilesets: {len(self.tilesets)}")

    def _load_tileset(self, tileset_elem):
        """Load tileset and map GIDs to image paths"""
        firstgid = int(tileset_elem.get('firstgid'))

        # Handle external tileset
        source = tileset_elem.get('source')
        if source:
            tsx_path = os.path.join(self.base_dir, source)
            tsx_tree = ET.parse(tsx_path)
            tileset_elem = tsx_tree.getroot()

        tile_width = int(tileset_elem.get('tilewidth'))
        tile_height = int(tileset_elem.get('tileheight'))

        # Get image
        image_elem = tileset_elem.find('image')
        if image_elem is not None:
            image_source = image_elem.get('source')
            image_width = int(image_elem.get('width'))
            image_height = int(image_elem.get('height'))

            # Resolve image path
            image_path = os.path.join(self.base_dir, image_source)

            # Calculate tiles in tileset
            cols = image_width // tile_width
            rows = image_height // tile_height

            # Map each GID to image + coordinates
            for row in range(rows):
                for col in range(cols):
                    local_id = row * cols + col
                    gid = firstgid + local_id

                    self.tilesets[gid] = {
                        'image': image_path,
                        'x': col * tile_width,
                        'y': row * tile_height,
                        'width': tile_width,
                        'height': tile_height
                    }

        # Handle individual tile images
        for tile in tileset_elem.findall('tile'):
            tile_id = int(tile.get('id'))
            gid = firstgid + tile_id

            tile_image = tile.find('image')
            if tile_image is not None:
                image_source = tile_image.get('source')
                image_path = os.path.join(self.base_dir, image_source)

                self.tilesets[gid] = {
                    'image': image_path,
                    'x': 0,
                    'y': 0,
                    'width': int(tile_image.get('width', tile_width)),
                    'height': int(tile_image.get('height', tile_height))
                }

    def _parse_layer(self, layer_elem):
        """Parse layer data into tile grid"""
        width = int(layer_elem.get('width'))
        height = int(layer_elem.get('height'))

        data_elem = layer_elem.find('data')
        encoding = data_elem.get('encoding')
        compression = data_elem.get('compression')

        # Decode data
        if encoding == 'base64':
            raw_data = base64.b64decode(data_elem.text.strip())

            if compression == 'zlib':
                raw_data = zlib.decompress(raw_data)
            elif compression == 'gzip':
                import gzip
                raw_data = gzip.decompress(raw_data)

            # Parse as 4-byte little-endian integers
            tile_count = width * height
            tiles = struct.unpack(f'<{tile_count}I', raw_data)

            # Convert to 2D grid
            grid = []
            for y in range(height):
                row = []
                for x in range(width):
                    idx = y * width + x
                    row.append(tiles[idx])
                grid.append(row)

            return grid

        return None

    def get_chunk(self, chunk_x, chunk_y, layer_name='ground', chunk_size=16):
        """
        Get tiles for a specific chunk
        Returns list of sprite data: [{'x': px, 'y': py, 'texture': path}, ...]
        """
        if layer_name not in self.layers:
            return []

        layer = self.layers[layer_name]
        if not layer:
            return []

        sprites = []

        # Ensure chunk coordinates are integers
        chunk_x = int(chunk_x)
        chunk_y = int(chunk_y)
        chunk_size = int(chunk_size)

        # Calculate tile range for this chunk
        start_tile_x = chunk_x * chunk_size
        start_tile_y = chunk_y * chunk_size
        end_tile_x = start_tile_x + chunk_size
        end_tile_y = start_tile_y + chunk_size

        # Clamp to valid map bounds (don't allow negative indices)
        start_tile_x = max(0, start_tile_x)
        start_tile_y = max(0, start_tile_y)
        end_tile_x = min(end_tile_x, self.map_width)
        end_tile_y = min(end_tile_y, self.map_height)

        # If chunk is completely outside map bounds, return empty
        if start_tile_x >= self.map_width or start_tile_y >= self.map_height:
            return []
        if end_tile_x <= 0 or end_tile_y <= 0:
            return []

        # Tile rendering scale
        TILE_SCALE = 4

        for ty in range(start_tile_y, end_tile_y):
            for tx in range(start_tile_x, end_tile_x):
                if ty >= len(layer) or tx >= len(layer[ty]):
                    continue

                gid = layer[ty][tx]
                if gid == 0:  # Empty tile
                    continue

                # Get tile info
                if gid not in self.tilesets:
                    continue

                tile_info = self.tilesets[gid]

                # Calculate world position
                world_x = tx * self.tile_width * TILE_SCALE
                world_y = ty * self.tile_height * TILE_SCALE

                # Debug: log first few collision tiles
                if layer_name == 'collisions' and len(sprites) < 3:
                    print(f"[TMX DEBUG] Chunk({chunk_x},{chunk_y}) Tile({tx},{ty}) -> World({world_x},{world_y})")

                sprites.append({
                    'x': world_x,
                    'y': world_y,
                    'texture': tile_info['image'],
                    'tile_x': tile_info['x'],
                    'tile_y': tile_info['y'],
                    'tile_width': tile_info['width'],
                    'tile_height': tile_info['height']
                })

        return sprites

    def get_visible_chunks(self, center_x, center_y, chunk_size=16, radius=2):
        """
        Get all chunks visible around a center point
        Returns dict: {(cx, cy, layer): [sprites...]}
        """
        TILE_SIZE = self.tile_width
        TILE_SCALE = 4

        # Convert world position to chunk
        tile_x = center_x // (TILE_SIZE * TILE_SCALE)
        tile_y = center_y // (TILE_SIZE * TILE_SCALE)
        center_chunk_x = tile_x // chunk_size
        center_chunk_y = tile_y // chunk_size

        chunks = {}

        for layer_name in self.layers.keys():
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    cx = center_chunk_x + dx
                    cy = center_chunk_y + dy

                    key = (cx, cy, layer_name)
                    chunks[key] = self.get_chunk(cx, cy, layer_name, chunk_size)

        return chunks