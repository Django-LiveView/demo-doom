import os
import threading
import time

import numpy as np
import vizdoom
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe
from liveview import liveview_handler, send
from PIL import Image
from vizdoom import DoomGame, Mode, ScreenFormat, ScreenResolution

# Global game state
# The browser paints about 250,000 divs per second (width * height * fps).
# Above that, frames queue up in the WebSocket and the controls lag seconds
# behind: 150x150 at 10 fps stays within it
game_instances = {}
game_threads = {}
running_games = {}
width = int(os.environ.get("DOOM_WIDTH", 150))
height = int(os.environ.get("DOOM_HEIGHT", 150))
fps = int(os.environ.get("DOOM_FPS", 10))
# The grid always takes 600px on screen
cell_size = 600 // width


def init_doom():
	"""Initialize ViZDoom game"""
	game = DoomGame()
	game.set_doom_game_path("/tmp/doom1.wad")
	game.set_doom_map("E1M1")
	game.set_screen_resolution(ScreenResolution.RES_320X240)
	game.set_screen_format(ScreenFormat.RGB24)
	game.set_render_hud(False)
	game.set_render_minimal_hud(False)
	game.set_render_crosshair(False)
	game.set_render_weapon(True)
	game.set_render_decals(False)
	game.set_render_particles(False)
	game.set_window_visible(False)
	game.set_mode(Mode.PLAYER)
	game.set_available_buttons(
		[
			vizdoom.Button.MOVE_FORWARD,
			vizdoom.Button.TURN_LEFT,
			vizdoom.Button.TURN_RIGHT,
			vizdoom.Button.ATTACK,
			vizdoom.Button.USE,
		]
	)
	game.init()
	return game


def game_loop(consumer, room):
	"""Game loop running in background thread"""
	global running_games, game_instances

	game = game_instances.get(room)
	if not game:
		return

	while running_games.get(room, False):
		frame_start = time.monotonic()
		try:
			if game.is_episode_finished():
				game.new_episode()

			# Execute no action by default
			game.make_action([0, 0, 0, 0, 0], 1)
			state = game.get_state()

			if state:
				# Get screen buffer and resize
				screen_buffer = state.screen_buffer

				# Resize frame
				img = Image.fromarray(screen_buffer)
				img = img.resize((width, height), Image.Resampling.NEAREST)
				frame = np.array(img)

				# Build the pixel divs here: looping over 40,000 cells in the
				# template engine takes longer than a whole frame
				pixels = mark_safe(
					"".join(
						[
							f'<div style="background-color: rgb({r},{g},{b});"></div>'
							for r, g, b in frame.reshape(-1, 3).tolist()
						]
					)
				)

				# Render HTML
				html = render_to_string(
					"doom_pixel_component.html",
					{
						"pixels": pixels,
						"width": width,
						"height": height,
						"cell_size": cell_size,
					},
				)

				# Broadcast update to all clients
				send(consumer, {"target": "#doom-container", "html": html}, broadcast=True)

			# Sleep only what is left of the frame budget, so processing time
			# does not lower the frame rate
			time.sleep(max(0, 1 / fps - (time.monotonic() - frame_start)))

		except Exception as e:
			print(f"Error in game loop: {e}")
			time.sleep(1)

	# Cleanup
	if room in game_instances:
		game_instances[room].close()
		del game_instances[room]


@liveview_handler("start_doom")
def start_doom(consumer, content):
	"""Start streaming, or restart the level if it is already running"""
	room = "shared"  # Force all clients to use the same room

	if room not in running_games or not running_games[room]:
		# Initialize game
		game_instances[room] = init_doom()
		running_games[room] = True

		# Start game loop thread
		thread = threading.Thread(target=game_loop, args=(consumer, room), daemon=True)
		game_threads[room] = thread
		thread.start()
	else:
		# Already running: restart the current level
		game = game_instances.get(room)
		if game:
			game.new_episode()


@liveview_handler("stop_doom")
def stop_doom(consumer, content):
	"""Stop ViZDoom streaming"""
	room = "shared"
	running_games[room] = False


@liveview_handler("move_forward")
def move_forward(consumer, content):
	"""Move forward in game"""
	room = "shared"
	game = game_instances.get(room)
	if game:
		game.make_action([1, 0, 0, 0, 0], 4)


@liveview_handler("turn_left")
def turn_left(consumer, content):
	"""Turn left in game"""
	room = "shared"
	game = game_instances.get(room)
	if game:
		game.make_action([0, 1, 0, 0, 0], 4)


@liveview_handler("turn_right")
def turn_right(consumer, content):
	"""Turn right in game"""
	room = "shared"
	game = game_instances.get(room)
	if game:
		game.make_action([0, 0, 1, 0, 0], 4)


@liveview_handler("shoot")
def shoot(consumer, content):
	"""Shoot weapon"""
	room = "shared"
	game = game_instances.get(room)
	if game:
		game.make_action([0, 0, 0, 1, 0], 4)


@liveview_handler("use_action")
def use_action(consumer, content):
	"""Use / open doors and switches"""
	room = "shared"
	game = game_instances.get(room)
	if game:
		game.make_action([0, 0, 0, 0, 1], 8)
