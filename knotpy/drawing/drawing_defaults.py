"""Default values of the drawing parameters."""

_DEFAULT_LAYOUT = "circle_packing"  # or "relaxed", "orthogonal"
_DEFAULT_ROTATION = 0.0  # degrees, counterclockwise
# Arc
_DEFAULT_ARC_COLOR = "tab:blue"
_DEFAULT_ARC_WIDTH = 4.0  # strand width
_DEFAULT_ARC_STYLE = "solid"  # or "dashed", "dotted", "dashdot"
_DEFAULT_ARC_ALPHA = None  # transparency, None = fully opaque
_DEFAULT_ARC_STROKE_WIDTH = None  # width of the border around the strand
_DEFAULT_ARC_STROKE_COLOR = "white"
_DEFAULT_ARC_STROKE_ALPHA = None
_DEFAULT_GAP = 0.1  # arc break at under-passing
_MINIMAL_GAP = 3.0  # smallest default gap, relative to the arc width, except at short strands
_DEFAULT_CMAP = None
# Vertex
_DEFAULT_VERTEX_COLOR = "black"
_DEFAULT_VERTEX_SIZE = 2.5  # diameter, relative to the arc width
_DEFAULT_VERTEX_ALPHA = None
_DEFAULT_VERTEX_STROKE_COLOR = "black"
_DEFAULT_VERTEX_STROKE_WIDTH = 0
_DEFAULT_VERTEX_STROKE_ALPHA = None
# Virtual crossing
_DEFAULT_VIRTUAL_COLOR = None  # color of the circle around the crossing, None = average color of the strands
_DEFAULT_VIRTUAL_SIZE = 5.0  # diameter of the circle, relative to the arc width
_DEFAULT_VIRTUAL_WIDTH = 0.48  # width of the circle, relative to the arc width
# Arrow
_DEFAULT_ARROW_COLOR = None  # defaults to the arc color
_DEFAULT_ARROW_WIDTH = 3.5  # relative to the arc width
_DEFAULT_ARROW_LENGTH = 2.8  # relative to the arc width
_DEFAULT_ARROW_STYLE = "open"  # or "closed"
_DEFAULT_ARROW_CAP_STYLE = "round"
_DEFAULT_ARROW_POSITION = "middle"
_DEFAULT_ARROW_ALPHA = None
# Labels
_DEFAULT_LABEL_ENDPOINTS = False
_DEFAULT_LABEL_ARCS = False
_DEFAULT_LABEL_NODES = False
_DEFAULT_LABEL_COLOR = "black"
_DEFAULT_LABEL_FONT_SIZE = 14
_DEFAULT_LABEL_FONT_FAMILY = None  # "serif", "sans-serif", "monospace", etc., None = Matplotlib's default
_DEFAULT_LABEL_HORIZONTAL_ALIGNMENT = "left"
_DEFAULT_LABEL_VERTICAL_ALIGNMENT = "top"
_DEFAULT_LABEL_ALPHA = None
# Title
_DEFAULT_TITLE = False  # True (name or notation of the diagram), False, or a string
_DEFAULT_TITLE_COLOR = "black"
_DEFAULT_TITLE_FONT_SIZE = 16
_DEFAULT_TITLE_FONT_FAMILY = "serif"
_DEFAULT_TITLE_ALPHA = None
# Other
_DEFAULT_SHOW_CIRCLE_PACKING = False  # draw the circles of the circle packing
_DEFAULT_PADDING_FRACTION = 0.05
_DEFAULT_SHOW_AXIS = False
_DEFAULT_SHOW = False
# Several diagrams in one figure
_DEFAULT_GRID_ARC_WIDTH = 2.0
_DEFAULT_GRID_GAP = 0.15
_GRID_CELL_SIZE = 2.5  # width and height of the space for one diagram, in inches
# Export
_DEFAULT_IGNORE_DRAWING_ERRORS = False
_DEFAULT_SHOW_PROGRESS = True

# Z-order (stacking) of the plot elements, lower values are drawn first.
_Z_CIRCLES = 0
_Z_ARC_STROKE = 1
_Z_ARC = 2
_Z_ENDPOINT_STROKE_UNDER = 1
_Z_ENDPOINT_UNDER = 2
_Z_ENDPOINT_STROKE_OVER = 3
_Z_ENDPOINT_OVER = 4
_Z_ARROW = 5
_Z_VERTEX = 6
_Z_TEXT = 7
