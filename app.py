
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Study Calendar | Smart Curriculum</title>

    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            padding: 25px;
            font-family: Arial, sans-serif;
            background: #f4f7fb;
            color: #243047;
        }

        .container {
            max-width: 1100px;
            margin: auto;
        }

        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 15px;
            margin-bottom: 20px;
        }

        h1 {
            margin: 0;
            color: #243b70;
        }

        .nav {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 25px;
        }

        .nav a, .nav button {
            padding: 10px 15px;
            border: none;
            border-radius: 7px;
            background: #e4eaf7;
            color: #243b70;
            text-decoration: none;
            cursor: pointer;
            font-size: 14px;
        }

        .nav a:hover, .nav button:hover {
            background: #d2dcf2;
        }

        .calendar-card {
            background: white;
            padding: 22px;
            border-radius: 12px;
            box-shadow: 0 3px 15px rgba(0,0,0,0.06);
        }

        .month-navigation {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            margin-bottom: 20px;
        }

        .month-navigation a {
            padding: 9px 14px;
            border-radius: 7px;
            background: #3157a4;
            color: white;
            text-decoration: none;
        }

        .month-navigation a:hover {
            background: #243f7a;
        }

        .month-navigation h2 {
            margin: 0;
            text-align: center;
            color: #243b70;
        }

        .calendar-grid {
            display: grid;
            grid-template-columns: repeat(7, minmax(0, 1fr));
            gap: 7px;
        }

        .weekday {
            padding: 12px 5px;
            text-align: center;
            font-weight: bold;
            background: #eaf0fb;
            border-radius: 6px;
        }

        .day {
            min-height: 115px;
            padding: 9px;
            border: 1px solid #e1e6ef;
            border-radius: 7px;
            background: #fff;
        }

        .empty-day {
            background: #f7f8fa;
        }

        .today {
            border: 2px solid #3157a4;
            background: #f0f5ff;
        }

        .day-number {
            font-weight: bold;
            margin-bottom: 8px;
        }

        .event {
            padding: 6px;
            margin-top: 5px;
            border-radius: 5px;
            background: #e8efff;
            color: #244783;
            font-size: 12px;
            overflow-wrap: anywhere;
        }

        .completed {
            background: #e1f5e8;
            color: #247344;
        }

        .pending {
            background: #fff1d9;
            color: #94600b;
        }

        .no-events {
            color: #9aa3b2;
            font-size: 12px;
        }

        @media (max-width: 650px) {
            body {
                padding: 12px;
            }

            .calendar-card {
                padding: 10px;
            }

            .calendar-grid {
                gap: 3px;
            }

            .day {
                min-height: 85px;
                padding: 4px;
            }

            .weekday {
                font-size: 11px;
                padding: 8px 2px;
            }

            .event {
                font-size: 10px;
                padding: 4px;
            }

            .month-navigation a {
                padding: 7px;
                font-size: 12px;
            }

            .month-navigation h2 {
                font-size: 17px;
            }
        }
    </style>
</head>

<body>
<div class="container">

    <div class="header">
        <h1>Study Calendar</h1>
        <p>Plan your study activities</p>
    </div>

    <div class="nav">
        <a href="{{ url_for('home') }}">Dashboard</a>
        <a href="{{ url_for('subjects') }}">Subjects</a>
        <a href="{{ url_for('study_planner') }}">Study Planner</a>
        <a href="{{ url_for('reminders') }}">Reminders</a>
        <a href="{{ url_for('report') }}">Reports</a>
        <a href="{{ url_for('profile') }}">Profile</a>

        <form method="POST" action="{{ url_for('logout') }}">
            <input type="hidden" name="csrf_token" value="{{ csrf_token }}">
            <button type="submit">Logout</button>
        </form>
    </div>

    <div class="calendar-card">

        <div class="month-navigation">
            <a href="{{ url_for('study_calendar', year=previous_year, month=previous_month) }}">
                ← Previous
            </a>

            <h2>{{ month_name }} {{ year }}</h2>

            <a href="{{ url_for('study_calendar', year=next_year, month=next_month) }}">
                Next →
            </a>
        </div>

        <div class="calendar-grid">

            {% for day_name in ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'] %}
                <div class="weekday">{{ day_name }}</div>
            {% endfor %}

            {% for week in month_weeks %}
                {% for day in week %}

                    {% if day == 0 %}
                        <div class="day empty-day"></div>
                    {% else %}

                        <div class="day {% if today.year == year and today.month == month and today.day == day %}today{% endif %}">

                            <div class="day-number">{{ day }}</div>

                            {% if day in events_by_day %}
                                {% for activity in events_by_day[day] %}

                                    <div class="event {% if activity.status == 'Completed' %}completed{% else %}pending{% endif %}">
                                        <strong>{{ activity.title }}</strong>

                                        {% if activity.subject_name %}
                                            <br>{{ activity.subject_name }}
                                        {% endif %}

                                        <br>{{ activity.status }}
                                    </div>

                                {% endfor %}
                            {% else %}
                                <div class="no-events">No activities</div>
                            {% endif %}

                        </div>

                    {% endif %}

                {% endfor %}
            {% endfor %}

        </div>
    </div>
</div>
</body>
</html>
