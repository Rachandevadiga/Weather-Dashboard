# Phase 3 - Step 4: Power BI 3-Page Dashboard Blueprint

This blueprint maps every visual in `weather_dashboard.pbix` to the exact tables (`weather`, `cities`, `calendar`) and `_Measures` created in Steps 1 and 2.

---

## Page 1: `Overview` (Rename `Page 1` -> `Overview`)

**Layout:** Top row of KPI cards, bottom-left Map, bottom-right Bar Chart.

1. **Optional Top Slicer (Season Filter)**
   - **Visual:** Slicer
   - **Field:** `weather[season]`
   - **Format:** Slicer settings -> Style -> **Tile** (horizontal pills: Winter, Spring, Summer, Autumn)

2. **4 Champion KPI Cards (Top Row)**
   - **Visual:** 4 separate **Card** visuals side by side:
     1. **Hottest City** -> `_Measures[Hottest City]`
     2. **Coldest City** -> `_Measures[Coldest City]`
     3. **Rainiest City** -> `_Measures[Rainiest City]`
     4. **Windiest City** -> `_Measures[Windiest City]`
   - *(Tip: You can also add a 5th/6th card for `Avg Mean Temp` and `Total Rainfall (mm)` if space permits.)*

3. **City Bubble Map (Bottom Left)**
   - **Visual:** Map
   - **Location:** `cities[city]`
   - **Latitude:** `cities[latitude]`
   - **Longitude:** `cities[longitude]`
   - **Bubble size:** `_Measures[Avg Mean Temp]`
   - **Tooltips:** `_Measures[Total Rainfall (mm)]`, `_Measures[Heatwave Days]`, `_Measures[Rainy Day %]`
   - **Title:** `City Weather Map (Bubble Size = Avg Temp)`

4. **Annual Avg Temperature Bar Chart (Bottom Right)**
   - **Visual:** Clustered bar chart
   - **Y-axis:** `cities[city]`
   - **X-axis:** `_Measures[Avg Mean Temp]`
   - **Data labels:** On
   - **Sort:** Descending by `Avg Mean Temp`
   - **Title:** `Annual Average Temperature by City (°C)`

---

## Page 2: `City Deep Dive`

**Layout:** Header + City Slicer on top, 2 charts in the middle, Gauge + Monthly Table on the bottom.

1. **City Slicer (Top Left)**
   - **Visual:** Slicer
   - **Field:** `cities[city]`
   - **Format:** Slicer settings -> Style -> **Dropdown** (or **Tile**), **Single select = On**

2. **Drill-Through Setup (Connects Page 1 -> Page 2)**
   - With nothing selected on Page 2, look at the **Visualizations** pane -> **Drill-through** section at the bottom.
   - Drag `cities[city]` into **Add drill-through fields here**.
   - Power BI automatically adds a **Back** button (`<-`) in the top-left corner.
   - Now on Page 1, right-click any city on the Map or Bar Chart -> **Drill through -> City Deep Dive**.

3. **Monthly Temperature Trend (Middle Left)**
   - **Visual:** Line chart
   - **X-axis:** `calendar[month_name]` *(already sorted by `month_num`)*
   - **Y-axis:** `_Measures[Avg Max Temp]`, `_Measures[Avg Mean Temp]`, `_Measures[Avg Min Temp]`
   - **Title:** `Monthly Temperature Trend (Max / Mean / Min)`

4. **Monthly Rainfall (Middle Right)**
   - **Visual:** Clustered column chart
   - **X-axis:** `calendar[month_name]`
   - **Y-axis:** `_Measures[Total Rainfall (mm)]`
   - **Data labels:** On
   - **Title:** `Monthly Total Rainfall (mm)`

5. **Heatwave Days Gauge (Bottom Left)**
   - **Visual:** Gauge
   - **Value:** `_Measures[Heatwave Days]`
   - **Maximum value:** Set static max to `40` (or `50`) under Format -> Gauge axis
   - **Title:** `Heatwave Days Count`

6. **Monthly Summary Table (Bottom Right)**
   - **Visual:** Table
   - **Columns:**
     - `calendar[month_name]`
     - `_Measures[Avg Max Temp]`
     - `_Measures[Avg Min Temp]`
     - `_Measures[Total Rainfall (mm)]`
     - `_Measures[Rainy Days]`
     - `_Measures[Heatwave Days]`
   - **Title:** `Monthly Weather Summary`

---

## Page 3: `City Comparator`

**Layout:** Multi-select City Slicer on top, Grouped Column Chart + Scatter Plot in the middle, Ranked Comparison Table at the bottom.

1. **Multi-Select City Slicer (Top)**
   - **Visual:** Slicer
   - **Field:** `cities[city]`
   - **Format:** Slicer settings -> Style -> **Tile** (Multi-select enabled: hold `Ctrl` or turn **Multi-select with Ctrl = Off** under Selection so clicking toggles cities easily).

2. **Monthly Temperature Comparison (Middle Left)**
   - **Visual:** Clustered column chart
   - **X-axis:** `calendar[month_name]`
   - **Y-axis:** `_Measures[Avg Mean Temp]`
   - **Legend:** `cities[city]`
   - **Title:** `Monthly Average Temperature Comparison`

3. **Temperature vs Rainfall Scatter Plot (Middle Right)**
   - **Visual:** Scatter chart
   - **Values (Details):** `cities[city]`
   - **X-axis:** `_Measures[Avg Mean Temp]`
   - **Y-axis:** `_Measures[Total Rainfall (mm)]`
   - **Size:** `_Measures[Heatwave Days]`
   - **Legend:** `cities[city]`
   - **Category labels:** On (shows city names directly next to each dot)
   - **Title:** `Avg Temperature vs Total Rainfall (Size = Heatwave Days)`

4. **Ranked Side-by-Side Stats Table (Bottom)**
   - **Visual:** Table
   - **Columns:**
     - `cities[city]`
     - `_Measures[Avg Mean Temp]`
     - `_Measures[Peak Max Temp]`
     - `_Measures[Lowest Min Temp]`
     - `_Measures[Total Rainfall (mm)]`
     - `_Measures[Rainy Day %]`
     - `_Measures[Heatwave Days]`
   - **Sort:** Click `Avg Mean Temp` column header to sort descending.
   - **Title:** `City-by-City Ranked Comparison`
