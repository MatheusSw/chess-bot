import os
import time
import berserk
from berserk.exceptions import ResponseError
from stockfish import Stockfish

# === CONFIG ===
STOCKFISH_PATH = 'stockfish/stockfish-windows-x86-64-avx2'
STOCKFISH_THREADS = 8
STOCKFISH_MIN_TIME_MS = 1000
RATE_LIMIT_TIMEOUT = 60
MAKE_MOVE_INTERVAL_SECONDS = 1
AI_LEVEL = 7
UNLIMITED_TIME = True

# === INIT STOCKFISH ===
stockfish = Stockfish(path=STOCKFISH_PATH, depth=15)
stockfish.update_engine_parameters({
    "Threads": STOCKFISH_THREADS,
    "Minimum Thinking Time": STOCKFISH_MIN_TIME_MS
})

# === INIT BERSERK (LICHESS) ===
session = berserk.TokenSession(os.getenv('LICHESS_TOKEN'))
client = berserk.Client(session=session)

bot_id = client.account.get()['id']
def play_bot():
    """Start a new AI game and handle moves."""
    ai_game = client.challenges.create_ai(AI_LEVEL, color="black")
    game_id = ai_game['id']
    print(f"Game started against AI (level {AI_LEVEL}): {game_id}")

    for event in client.bots.stream_game_state(game_id):
        try:
            if event.get('status') == 'mate':
                print(f"Status changed to {event.get('status')}")
                return

            process_event(event, game_id)
        except ResponseError as e:
            handle_response_error_game_started(e, event, game_id)
        except Exception as e:
            print(f"Unexpected error: {e}")


def process_event(event, game_id):
    """Process each event from the Lichess stream."""
    event_type = event.get('type')

    if event_type == 'gameFull':
        # Initial game state
        state = event.get('state', {})
        
        moves = parse_moves(state.get('moves', ''))
        if event.get('white', {}).get('id') != bot_id:
            # Opponent starts
            return

        play_best_move(moves, game_id)

    elif event_type == 'gameState':
        if event.get('status') == 'mate':
            print(f"Status changed to {event.get('status')}")
            time.sleep(300)

        # Ongoing moves
        moves = parse_moves(event.get('moves', ''))
        if is_my_turn(event):
            play_best_move(moves, game_id)


def is_my_turn(event):
    """Check if it's our turn based on event data."""
    moves = parse_moves(event.get('moves', ''))
    my_color_white = event.get('white', {}).get('id') == bot_id
    return (len(moves) % 2 == 0 and my_color_white) or (len(moves) % 2 == 1 and not my_color_white)


def play_best_move(moves, game_id):
    """Calculate and play the best move."""
    if not moves:
        print("No moves yet, starting position.")

    stockfish.set_position(moves)

    best_move = stockfish.get_best_move()

    if best_move:
        print(f"My turn. Best move: {best_move}")

        if UNLIMITED_TIME:
            print(f"Unlimited time is set, will wait some time before making move")
            time.sleep(MAKE_MOVE_INTERVAL_SECONDS)

        client.bots.make_move(game_id, best_move)

        print(f"Played move {best_move}")
    else:
        print("No legal moves found.")


def handle_response_error_game_started(e, event, game_id):
    handle_response_error(e)
    moves = parse_moves(event.get('moves', ''))
    if is_my_turn(event):
        play_best_move(moves, game_id)


def handle_response_error(e):
    """Handle Lichess API rate limiting or errors."""
    if e.status_code == 429:
        print(f"Rate limited by Lichess. Waiting {RATE_LIMIT_TIMEOUT} seconds...")
        time.sleep(RATE_LIMIT_TIMEOUT)
    else:
        raise


def parse_moves(moves):
    return moves.split(' ')


if __name__ == "__main__":
    while True:
        try:
            play_bot()
        except ResponseError as e:
            handle_response_error(e)
