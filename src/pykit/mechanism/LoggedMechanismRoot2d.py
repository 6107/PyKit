# ------------------------------------------------------------------------ #
#      o-o      o                o                                         #
#     /         |                |                                         #
#    O     o  o O-o  o-o o-o     |  oo o--o o-o o-o                        #
#     \    |  | |  | |-' |   \   o | | |  |  /   /                         #
#      o-o o--O o-o  o-o o    o-o  o-o-o--O o-o o-o                        #
#             |                           |                                #
#          o--o                        o--o                                #
#                        o--o      o         o                             #
#                        |   |     |         |  o                          #
#                        O-Oo  o-o O-o  o-o -o-    o-o o-o                 #
#                        |  \  | | |  | | |  |  | |     \                  #
#                        o   o o-o o-o  o-o  o  |  o-o o-o                 #
#                                                                          #
#    Jemison High School - Huntsville Alabama                              #
# ------------------------------------------------------------------------ #

from ntcore import DoublePublisher, NetworkTable
from wpimath import Pose3d, Rotation3d, Translation2d
from wpimath.units import meters

from pykit.logtable import LogTable
from pykit.mechanism.LoggedMechanismObject2d import LoggedMechanismObject2d


class LoggedMechanismRoot2d(LoggedMechanismObject2d):
    """Root node for a 2D mechanism tree structure with NetworkTable integration.

    Represents the base (anchor) point of a 2D mechanism visualization system.
    Unlike LoggedMechanismObject2d, root nodes have fixed 2D coordinates that serve
    as the starting point for all child mechanism objects. The root publishes its
    position to NetworkTable for real-time visualization in Elastic like AdvantageScope.

    Roots act as containers for child LoggedMechanismObject2d nodes, forming a tree
    hierarchy that can be recursively converted to 3D poses for 3D visualization.
    Each root maintains DoublePublishers for its X and Y coordinates to enable
    dynamic position updates during operation.

    Coordinate System:
        2D Input: XZ plane (X forward, Z up)
        3D Output: XYZ space (X forward, Y left, Z up) with Y=0 for mechanism plane

    Attributes:
        _name (str): Unique identifier for this root node.
        _x (meters): X coordinate of the root's position in meters.
        _y (meters): Y (or Z in 2D terms) coordinate of the root's position in meters.
        _objects (Dict[str, LoggedMechanismObject2d]): Child mechanism objects keyed by name.
        _table (Optional[NetworkTable]): Reference to the NetworkTable for publishing data.
        _x_publisher (Optional[DoublePublisher]): Publisher for X coordinate updates.
        _y_publisher (Optional[DoublePublisher]): Publisher for Y coordinate updates.
    """

    def __init__(self, name: str, x: meters, y: meters):
        """Initialize a new mechanism root node.

        Creates a new root at the specified 2D coordinates. The root initializes
        empty of children and is not yet connected to a NetworkTable. Call update()
        to establish the NetworkTable connection for publishing coordinates.

        Args:
            name (str): Unique identifier for this root node. Used as the key in
                parent structures and for NetworkTable subtable organization.
            x (meters): Initial X coordinate of the root in meters.
            y (meters): Initial Y coordinate (Z in 2D space) of the root in meters.

        Note:
            Coordinates represent positions in the 2D mechanism plane. When converted
            to 3D, these map to X and Z coordinates with Y set to 0.
        """
        super().__init__(name)
        self._x: meters = x
        self._y: meters = y
        self._x_publisher: DoublePublisher | None = None
        self._y_publisher: DoublePublisher | None = None

    def close(self) -> None:
        """Recursively close this root and all child objects, freeing resources.

        Properly shuts down all NetworkTable publishers and recursively closes all
        child mechanism objects. This should be called when the mechanism is no longer
        needed to ensure clean resource cleanup and prevent memory leaks or lingering
        NetworkTable entries.
        """
        x_pub, self._x_publisher = self._x_publisher, None
        y_pub, self._y_publisher = self._y_publisher, None

        if x_pub:
            x_pub.close()

        if y_pub:
            y_pub.close()

        super().close()

    def set_position(self, x: meters | Translation2d, y: meters | None = None) -> None:
        """Update the root's 2D position and publish to NetworkTable.

        Changes the coordinates of this root node and immediately publishes the
        new values to NetworkTable via the X and Y publishers. This allows dynamic
        repositioning of the mechanism's origin during operation (e.g., updating
        a mount point position).

        Args:
            x (meters | Translation2d): New X coordinate in meters, or a ``Translation2d``
                holding both coordinates (in which case ``y`` must be omitted).
            y (meters | None): New Y coordinate (Z in 2D terms) in meters.

        Note:
            Changes are immediately flushed to NetworkTable publishers if one is
            connected. The mechanism's 3D representation updates automatically in
            connected Elastic.
        """
        if isinstance(x, Translation2d):
            x, y = x.x, x.y
        elif y is None:
            raise TypeError("set_position requires a Translation2d or both x and y")
        with self._lock:
            self._x, self._y = x, y
            self.flush()

    def get_position(self) -> list[float]:
        """Return the root's position as ``[x, y]`` (a copy)."""
        with self._lock:
            return [self._x, self._y]

    def get_x(self) -> meters:
        """Return the root's X coordinate."""
        with self._lock:
            return self._x

    def get_y(self) -> meters:
        """Return the root's Y coordinate."""
        with self._lock:
            return self._y

    def get_object2d_range(self) -> float:
        """A root has no extent (AdvantageKit returns 0)."""
        return 0.0

    def get_angle(self) -> float:
        """A root has no angle (AdvantageKit returns 0)."""
        return 0.0

    def update_entries(self, table: NetworkTable) -> None:
        """Create the X and Y publishers on ``table`` (closing any previous ones) and flush the position.

        Called by ``update`` (inherited), which also connects all child objects to their subtables.
        """
        with self._lock:
            if self._x_publisher is not None:
                self._x_publisher.close()

            self._x_publisher = table.get_double_topic("x").publish()

            if self._y_publisher is not None:
                self._y_publisher.close()

            self._y_publisher = table.get_double_topic("y").publish()
            self.flush()

    def flush(self) -> None:
        """Publish the current coordinates to NetworkTable.

        Sends the current X and Y coordinates to their respective NetworkTable
        publishers. Called automatically after position updates or table connection,
        but can be called manually to force a refresh of values in NetworkTable.

        Note:
            Safe to call even if no NetworkTable is connected; publishers simply
            won't exist and the operation is a no-op.
        """
        if self._x_publisher is not None:
            self._x_publisher.set(self._x)

        if self._y_publisher is not None:
            self._y_publisher.set(self._y)

    def log_output(self, table: LogTable) -> None:
        """Recursively log the root position and all children to a LogTable.

        Writes the root's current X and Y coordinates to the provided LogTable
        subtable, then recursively logs all child mechanism objects. Used for
        AdvantageScope integration during telemetry recording and replay analysis.

        Args:
            table (LogTable): The LogTable to write data to. Child objects will
                each write to their own subtable with their name as the key.

        Note:
            This method is typically called by higher-level mechanism managers
            during the logging phase of each robot periodic cycle.
        """
        with self._lock:
            x, y = self._x, self._y
        table.put("x", x)
        table.put("y", y)
        # AdvantageKit logs the root position as a double[2] under "position"; x/y are kept for older readers
        table.put("position", [x, y])

        super().log_output(table)

    def log_to(self, table) -> None:
        """Log the position then the children through the 2027 ``telemetry`` API."""
        with self._lock:
            table.log("position", [self._x, self._y])
            super().log_to(table)

    def generate3d_mechanism(self, seed: Pose3d | None = None) -> list[Pose3d]:
        """Convert this 2D mechanism tree into a series of 3D poses for visualization.

        Transforms the 2D mechanism structure (with root at 2D coordinates and child
        objects at angles/lengths) into a depth-first sequence of 3D Pose3d objects.
        Poses are generated using the standard FRC coordinate frame: +X forward,
        +Y left, +Z up. The mechanism plane lies at Y=0.

        The conversion accounts for the coordinate system transformation:
            - 2D: XZ plane (X forward, Z up)
            - 3D: XYZ space (Y left is perpendicular to mechanism plane)

        Each child object's 2D angle is converted to 3D pitch rotation (with negation
        because 2D positive rotation opposes 3D positive pitch).

        Returns:
            List[Pose3d]: All poses generated in depth-first order. Each pose represents
                a pivot point in the mechanism. Poses are in the order children were
                appended to the root, with each child's descendants following immediately.

        Note:
            - The root's own position becomes the initial transform context
            - The first pose of each child is at the root's position with rotation
            - Subsequent poses follow the ligament/object's length in the rotated frame
            - This output is suitable for publishing to Mechanism2d visualizations
        """
        if seed is None:
            # Coordinate shift: 2D XZ plane to 3D XYZ plane (Y=0 for mechanism plane)
            with self._lock:
                seed = Pose3d(self._x, 0, self._y, Rotation3d())

        return super().generate3d_mechanism(seed)
