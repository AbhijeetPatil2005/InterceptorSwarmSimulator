import sys

def main():
    try:
        import pygame
    except ImportError:
        print("pygame not installed. Run: pip install pygame")
        sys.exit(1)

    from visualization.pygame_renderer import C2Renderer
    print("Starting Air Defense C2 Console...")
    C2Renderer().run()

if __name__ == "__main__":
    main()
