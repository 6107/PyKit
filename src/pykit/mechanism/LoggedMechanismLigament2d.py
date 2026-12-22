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
"""
Logged Mechanism Ligament 2D Module

This module provides LoggedMechanismLigament2d, representing a line segment
(ligament) within a 2D mechanism visualization. Ligaments form the edges of
a mechanism structure, connecting pivot points and representing rigid links,
flexible members, or constraints.

A ligament has:
- Position: Determined by its parent joint
- Length: Distance from parent to end point
- Angle: Rotation from parent coordinate frame
- Color: Visual appearance in Elastic
- Line weight: Thickness of the rendered line

Ligaments support real-time visualization in Elastic (and
AdvantageScope) with NetworkTables two-way binding for interactive updates.

Typical Usage:
    ```python
    root = mechanism.get_root("Base", 5.0, 5.0)
    ligament = root.appendLigament2d("Arm", length=3.0, angle=45.0)
    ligament.set_color(Color8Bit(Color.RED))
    ligament.set_line_weight(5.0)
    ```

Credit: Jemison High School - Huntsville Alabama
"""

# ...existing header comments...

# from ntcore import DoubleEntry, StringEntry, StringPublisher
from ntcore import DoubleEntry, NetworkTable, StringEntry, StringPublisher
from wpimath import Rotation2d
from wpimath.units import degrees, meters
from wpiutil import Color8Bit

from pykit.logtable import LogTable
from pykit.mechanism.LoggedMechanismObject2d import LoggedMechanismObject2d


class LoggedMechanismLigament2d(LoggedMechanismObject2d):
    """
    A line segment component representing a rigid or flexible member in a 2D mechanism.

    LoggedMechanismLigament2d represents a visual line segment (ligament) in a mechanism,
    typically emanating from a root joint or parent ligament endpoint. Ligaments are the
    primary structural elements of mechanism visualizations and typically represent:
    - Rigid links (arms, shafts)
    - Flexible members (belts, chains)
    - Constraints or guides

    Coordinate System:
    A ligament extends from its parent position at the specified angle and length.
    The parent is typically a LoggedMechanismRoot2d or another LoggedMechanismLigament2d
    endpoint. The angle is measured in the parent's coordinate frame.

    Angle Convention:
    - 0° points to the right (+X direction)
    - 90° points up (+Y direction)
    - 180° points left (-X direction)
    - 270° points down (-Y direction)

    NetworkTables Integration:
    When published to a Elastic, creates NetworkTables entries for:
    - "angle": Current angle in degrees (bidirectional)
    - "length": Current length in meters (bidirectional)
    - "color": Hex color string (bidirectional)
    - "weight": Line weight in pixels (bidirectional)
    - ".type": "line" (read-only, identifies component type)

    Elastic updates are bidirectional: changes made in the Elastic (e.g., via
    widgets) are reflected in the ligament state, and programmatic changes are
    immediately sent to the Elastic.

    Logging:
    Ligament state (angle, length, color, weight) is recorded to logs for replay
    and post-match analysis. This allows deterministic visualization reconstruction
    during log playback.

    Attributes:
        _angle (degrees): Current rotation in degrees from parent frame
        _length (meters): Distance from parent position to ligament endpoint
        _color (str): Hexadecimal color code (e.g., "#eb8934")
        _weight (float): Line thickness in pixels for visualization (default 10)
        _angle_entry (DoubleEntry): NT bidirectional angle binding
        _length_entry (DoubleEntry): NT bidirectional length binding
        _color_entry (StringEntry): NT bidirectional color binding
        _weight_entry (DoubleEntry): NT bidirectional weight binding
        _type_pub (StringPublisher): NT publisher for ".type" identifier

    Example:
        ```python
        from wpiutil import Color, Color8Bit
        from wpimath.units import meters, degrees

        # Create mechanism and root
        mechanism = LoggedMechanism2d(10.0, 10.0)
        root = mechanism.get_root("Base", 5.0, 5.0)

        # Create a ligament (45 degrees, 3 meters long, default color)
        arm = root.appendLigament2d("Arm", 3.0, 45.0)

        # Customize appearance
        arm.set_color(Color8Bit(Color.RED))
        arm.set_line_weight(5.0)

        # Update during robot operation
        arm.set_angle(Rotation2d.from_degrees(60.0))

        # Query current state
        current_angle = arm.get_angle()
        ```
    """

    def __init__(
        self,
        name: str,  # pylint: disable=too-many-positional-arguments
        length: meters,
        angle: degrees,
        linewidth: float | None = 10,
        color: Color8Bit | None = None,
    ):
        """
        Create a new ligament with the specified properties.

        A ligament is a line segment emanating from its parent (root or another ligament)
        at the given angle and extending for the specified length. The ligament can be
        customized with color and line weight.

        Args:
            name (str): The unique identifier for this ligament within its parent.
                Used in NetworkTables paths and logging. Should be descriptive
                (e.g., "Arm", "Joint1Link", "Shaft"). No leading "/" needed.
            length (meters): The distance from parent to ligament endpoint in meters.
                Positive values only. Typically 0.1 to 5.0 meters depending on scale.
            angle (degrees): The angle of the ligament from the parent frame in degrees.
                0° = right, 90° = up, 180° = left, 270° = down.
                Can be any value; multiples of 360 are equivalent.
            linewidth (Optional[float]): The thickness of the rendered line in pixels.
                Defaults to 10. Typical range 1-20 pixels. Affects visual prominence
                but not mechanism behavior.
            color (Optional[Color8Bit]): The RGB color for the ligament visualization.
                Defaults to orange (235, 137, 52) if not specified. Use Color8Bit
                with predefined colors (Color.RED, Color.BLUE) or custom RGB values.

        Raises:
            ValueError: Potentially raised by parent class if name is invalid.

        Side Effects:
            - Calls parent LoggedMechanismObject2d.__init__(name)
            - Initializes all NetworkTables entry references to None (created on demand)
            - Sets internal state for angle, length, color, and line weight
            - No NetworkTables publishing until updateEntries() is called

        Example:
            ```python
            ligament1 = LoggedMechanismLigament2d(
                "Arm",
                length=3.0,
                angle=45.0
            )

            ligament2 = LoggedMechanismLigament2d(
                "Link",
                length=2.5,
                angle=90.0,
                linewidth=8,
                color=Color8Bit(Color.GREEN)
            )
            ```
        """
        super().__init__(name)
        self._type_pub: StringPublisher | None = None
        self._angle_entry: DoubleEntry | None = None
        self._color_entry: StringEntry | None = None
        self._length_entry: DoubleEntry | None = None
        self._weight_entry: DoubleEntry | None = None

        self._angle: degrees = angle
        self._color: str = (color or Color8Bit(235, 137, 52)).hex_string()
        self._length: meters = length
        self._weight: float = linewidth

    def close(self) -> None:
        """
        Clean up all NetworkTables resources and publishers.

        Closes all NT entries and publishers, releasing resources. Should be called
        when the ligament is no longer needed or when the mechanism is being shut down.
        This is typically called automatically by the parent mechanism's close() method.

        Side Effects:
            - Closes parent resources via super().close()
            - Closes type publisher if created
            - Closes angle, color, length, and weight NT entries if created
            - Sets all entry references to None
            - Prevents further NetworkTables communication

        Note:
            After calling close(), do not call other methods on this ligament.
            Create a new instance if reuse is needed.

        Thread Safety:
            Not thread-safe. Call only from main robot thread.

        Example:
            ```python
            ligament.close()
            # ligament is now unusable
            ```
        """
        super().close()

        type_pub, self._type_pub = self._type_pub, None
        angle_entry, self._angle_entry = self._angle_entry, None
        color_entry, self._color_entry = self._color_entry, None
        length_entry, self._length_entry = self._length_entry, None
        weight_entry, self._weight_entry = self._weight_entry, None

        for resource in (
            type_pub,
            angle_entry,
            color_entry,
            length_entry,
            weight_entry,
        ):
            if resource is not None:
                resource.close()

    def set_angle(self, angle: degrees | Rotation2d) -> None:
        """
        Set the angle of this ligament from its parent frame.

        Updates the ligament rotation immediately in local state and syncs to
        NetworkTables if connected to a Elastic. Changes are visible in real-time
        during operation and recorded to logs for replay.

        Angle Convention:
        - 0° points to the right (+X in parent frame)
        - 90° points up (+Y in parent frame)
        - 180° points left (-X in parent frame)
        - 270° points down (-Y in parent frame)
        Angles wrap at 360° (e.g., 450° = 90°).

        Args:
            angle (degrees | Rotation2d): The new angle. Can be specified as:
                - A float/int in degrees (e.g., 45.0)
                - A Rotation2d object (automatically converts to degrees)
                Both positive and negative angles are supported.

        Side Effects:
            - Updates self._angle
            - If NetworkTables entry exists, publishes new angle to Elastic
            - Elastic visualization updates immediately

        Example:
            ```python
            ligament.set_angle(45.0)  # Direct angle
            ligament.set_angle(Rotation2d.from_degrees(90.0))  # From Rotation2d
            ligament.set_angle(-30.0)  # Negative angle (330°)
            ```
        """
        if isinstance(angle, Rotation2d):
            angle = angle.degrees()

        with self._lock:
            self._angle = angle

            if self._angle_entry is not None:
                self._angle_entry.set(angle)

    def get_angle(self) -> degrees:
        """
        Get the current angle of this ligament from its parent frame.

        Returns the angle in degrees. If NetworkTables is connected and the angle
        has been modified on the Elastic, this reflects the updated value.

        Returns:
            degrees: The current angle in degrees (0-360 range, but not clamped).
                Example: 45.0, 90.0, 180.0, etc.

        Side Effects:
            - If NetworkTables entry exists, synchronizes state from Elastic
            - Updates self._angle if Elastic modification is detected

        Example:
            ```python
            current_angle = ligament.get_angle()
            print(f"Ligament angle: {current_angle}°")
            ```
        """
        with self._lock:
            if self._angle_entry is not None:
                self._angle = self._angle_entry.get()

            return self._angle

    def set_length(self, length: meters) -> None:
        """
        Set the length of this ligament from its parent position.

        Updates the distance from the parent joint to the ligament endpoint.
        Changes are immediately reflected in the Elastic visualization and
        recorded to logs for deterministic replay.

        Args:
            length (meters): The new length in meters. Should be positive.
                Typical range 0.1 to 5.0 meters depending on mechanism scale.
                No explicit validation; cosmetic effects if zero or negative.

        Side Effects:
            - Updates self._length
            - If NetworkTables entry exists, publishes new length to Elastic
            - Elastic visualization updates in real-time

        Example:
            ```python
            ligament.set_length(3.5)  # Extend to 3.5 meters
            ```
        """
        with self._lock:
            self._length = length

            if self._length_entry is not None:
                self._length_entry.set(length)

    def get_length(self) -> meters:
        """
        Get the current length of this ligament.

        Returns the distance from the parent position to the ligament endpoint
        in meters. If NetworkTables is connected and the length has been modified
        on the Elastic, this reflects the updated value.

        Returns:
            meters: The current length in meters (e.g., 3.5, 2.0, etc.).

        Side Effects:
            - If NetworkTables entry exists, synchronizes state from Elastic
            - Updates self._length if Elastic modification is detected

        Example:
            ```python
            current_length = ligament.get_length()
            print(f"Ligament extends {current_length} meters")
            ```
        """
        with self._lock:
            if self._length_entry is not None:
                self._length = self._length_entry.get()

            return self._length

    def set_color(self, color: Color8Bit) -> None:
        """
        Set the color of this ligament for visualization.

        Changes the display color in Elastic immediately. The color is stored
        as a hexadecimal string and synchronized with NetworkTables.

        Args:
            color (Color8Bit): The new color using WPILib Color8Bit.
                Examples:
                - Color8Bit(Color.RED)
                - Color8Bit(255, 128, 0)  # Custom RGB
                - Color8Bit(0xFF0000)  # Direct hex

        Side Effects:
            - Updates self._color as hex string
            - If NetworkTables entry exists, publishes new color to Elastic
            - Elastic visualization updates immediately

        Example:
            ```python
            ligament.set_color(Color8Bit(Color.RED))
            ligament.set_color(Color8Bit(100, 200, 50))
            ```
        """
        with self._lock:
            self._color = color.hex_string()

            if self._color_entry is not None:
                self._color_entry.set(self._color)

    def get_color(self) -> Color8Bit:
        """
        Get the current color of this ligament.

        Returns the color as a Color8Bit object. If NetworkTables is connected
        and the color has been modified on the Elastic, this reflects the
        updated value.

        Returns:
            Color8Bit: The current color of the ligament. Can be inspected for
                RGB components or converted to other formats.

        Side Effects:
            - If NetworkTables entry exists, synchronizes state from Elastic
            - Updates self._color if Elastic modification is detected

        Example:
            ```python
            current_color = ligament.get_color()
            print(f"Ligament color: {current_color.hex_string()}")
            ```
        """
        with self._lock:
            if self._color_entry is not None:
                self._color = self._color_entry.get()

            hex_color = self._color.lstrip("#")
        return Color8Bit(
            int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
        )

    def set_line_weight(self, weight: float) -> None:
        """
        Set the line weight (thickness) of this ligament.

        Adjusts the pixel thickness of the rendered line. Thicker lines are more
        visually prominent; thinner lines create delicate visualizations. Changes
        are visible immediately in connected Elastic.

        Args:
            weight (float): The line thickness in pixels. Typical range 1-20.
                Common values: 1 (thin), 5 (medium), 10 (default), 20 (thick).
                Larger values may reduce performance if many ligaments are rendered.

        Side Effects:
            - Updates self._weight
            - If NetworkTables entry exists, publishes new weight to Elastic
            - Elastic visualization updates in real-time

        Example:
            ```python
            ligament.set_line_weight(5.0)   # Thin line
            ligament.set_line_weight(15.0)  # Thick line
            ```
        """
        with self._lock:
            self._weight = weight

            if self._weight_entry is not None:
                self._weight_entry.set(self._weight)

    def get_line_weight(self) -> float:
        """
        Get the current line weight (thickness) of this ligament.

        Returns the pixel thickness of the rendered line. If NetworkTables is
        connected and the weight has been modified on the Elastic, this reflects
        the updated value.

        Returns:
            float: The current line weight in pixels (e.g., 10.0, 5.0, etc.).

        Side Effects:
            - If NetworkTables entry exists, synchronizes state from Elastic
            - Updates self._weight if Elastic modification is detected

        Example:
            ```python
            current_weight = ligament.get_line_weight()
            print(f"Line thickness: {current_weight} pixels")
            ```
        """
        with self._lock:
            if self._weight_entry is not None:
                self._weight = self._weight_entry.get()

            return self._weight

    def update_entries(self, table: NetworkTable) -> None:
        """
        Initialize or update NetworkTables entries for this ligament.

        Creates bidirectional (get+set) NetworkTables entries for angle, length, color,
        and weight. After this call, changes made in the Elastic are reflected in
        the ligament state and vice versa. Typically called automatically when the
        mechanism is published to a Elastic.

        Existing entries are closed before creating new ones to prevent resource leaks
        if updateEntries is called multiple times.

        Created NT Entries:
        - ".type" (StringPublisher): "line" (identifies ligament type)
        - "angle" (DoubleEntry): Current angle in degrees
        - "length" (DoubleEntry): Current length in meters
        - "color" (StringEntry): Hex color string
        - "weight" (DoubleEntry): Line weight in pixels

        Args:
            table (NetworkTable): The NetworkTable subtable for this ligament.
                Typically provided by the parent mechanism or root.

        Side Effects:
            - Closes any existing publishers/entries
            - Creates new NT entries in the provided table
            - Ligament becomes visible and controllable in Elastic
            - All subsequent changes sync to the Elastic automatically

        Note:
            This method is called automatically by the mechanism framework and
            should not be called directly by user code.

        Example:
            ```python
            # Automatic (called by framework)
            nt_table = nt_instance.get_table("/LiveWindow/Mechanism")
            ligament.updateEntries(nt_table.get_sub_table("Arm"))
            ```
        """
        if self._type_pub is not None:
            self._type_pub.close()
        self._type_pub = table.get_string_topic(".type").publish()

        if self._angle_entry is not None:
            self._angle_entry.close()
        self._angle_entry = table.get_double_topic("angle").get_entry(0.0)

        if self._length_entry is not None:
            self._length_entry.close()
        self._length_entry = table.get_double_topic("length").get_entry(0.0)

        if self._color_entry is not None:
            self._color_entry.close()
        self._color_entry = table.get_string_topic("color").get_entry("")

        if self._weight_entry is not None:
            self._weight_entry.close()
        self._weight_entry = table.get_double_topic("weight").get_entry(0.0)

        self._type_pub.set("line")
        self._angle_entry.set(self._angle)
        self._length_entry.set(self._length)
        self._color_entry.set(self._color)
        self._weight_entry.set(self._weight)

    def log_output(self, table: LogTable) -> None:
        """
        Record the current ligament state to a log table for replay.

        Logs all ligament properties (type, angle, length, color, weight) to the
        provided LogTable snapshot. This enables deterministic recreation of the
        mechanism visualization during log replay. Also calls parent logOutput()
        to record inherited properties.

        Logged Entries:
        - ".type": "line" (identifies as ligament)
        - "angle": Current angle in degrees
        - "length": Current length in meters
        - "color": Hex color string
        - "weight": Line weight in pixels
        - Plus any entries from parent LoggedMechanismObject2d

        Args:
            table (LogTable): The log table snapshot to receive ligament data.
                Typically the root mechanism table or a subtable thereof.

        Side Effects:
            - Adds entries to table for this ligament
            - Calls parent.log_output(table) for inherited entries
            - Table is later flushed to disk/NetworkTables by Logger

        Example:
            ```python
            # Automatic via pykit logging
            table = LogTable(RobotController.get_monotonic_time())
            mechanism.log_output(table)
            # table entries include ligament data
            ```
        """
        with self._lock:
            table.put(".type", "line")
            table.put("angle", self._angle)
            table.put("length", self._length)
            table.put("color", self._color)
            table.put("weight", self._weight)

            super().log_output(table)

    def get_object2d_range(self) -> meters:
        """
        Get the range (extent) of this ligament for layout calculations.

        Returns the length of the ligament, which defines how far this component
        extends from its parent. Used by the mechanism visualization engine to
        calculate bounding boxes and layout geometry.

        Returns:
            meters: The length of the ligament in meters.
                Same as getLength().

        Example:
            ```python
            range_meters = ligament.getObject2dRange()
            print(f"Component extends {range_meters} from parent")
            ```
        """
        return self.get_length()
