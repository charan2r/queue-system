
import matplotlib
matplotlib.use("TkAgg")
import simpy
import pandas as pd
import matplotlib.pyplot as plt
import os


# helper functions for time parsing


def parse_timestamp(ts):
    _, time = ts.split()
    hour, minute = time.split(".")
    return int(hour) * 60 + int(minute)

def parse_duration(ts):
    mins, secs = ts.split(":")
    return int(mins) + float(secs) / 60



# load data from file


script_dir = os.path.dirname(os.path.abspath(__file__))
csv_path = os.path.join(script_dir, "queue_data.csv")

if not os.path.exists(csv_path):
    print(f"ERROR: CSV file not found at {csv_path}")
    exit(1)

df = pd.read_csv(csv_path)

df["arrival_minutes"] = df["arrival_time"].apply(parse_timestamp)
df["service_time"] = df["finish_time"].apply(parse_duration)

df = df.sort_values("arrival_minutes").reset_index(drop=True)
df["interarrival"] = df["arrival_minutes"].diff().fillna(0)




NUM_DOCTORS = 10


class QueueMonitor:
    def __init__(self, env, resource, until):
        self.env = env
        self.resource = resource
        self.until = until
        self.queue_length = []
        self.timestamps = []
        env.process(self.track())

    def track(self):
        while self.env.now < self.until:
            self.queue_length.append(len(self.resource.queue))
            self.timestamps.append(self.env.now)
            yield self.env.timeout(1)


def patient(env, pid, service_time, doctors, results):
    arrival_time = env.now

    with doctors.request() as req:
        yield req
        start = env.now
        waiting = start - arrival_time
        yield env.timeout(service_time)
        end = env.now

    results.append({
        "patient_id": pid,
        "arrival_time": arrival_time,
        "start_service": start,
        "end_service": end,
        "waiting_time": waiting,
        "service_time": service_time
    })


def arrival_process(env, df, doctors, results):
    for i, row in df.iterrows():
        yield env.timeout(row["interarrival"])
        env.process(patient(env, i, row["service_time"], doctors, results))


def run_sim(df):
    env = simpy.Environment()
    doctors = simpy.Resource(env, capacity=NUM_DOCTORS)

    sim_end_time = df["arrival_minutes"].max() + df["service_time"].max() + 10

    monitor = QueueMonitor(env, doctors, sim_end_time)
    results = []

    env.process(arrival_process(env, df, doctors, results))
    env.run(until=sim_end_time)

    return pd.DataFrame(results), monitor



# running simulation

results_df, monitor = run_sim(df)

print("\nSimulation Results")
print(results_df.head())

total_time = results_df["end_service"].max()
total_service_time = results_df["service_time"].sum()
utilization = total_service_time / (NUM_DOCTORS * total_time)

print("\n--- PERFORMANCE SUMMARY ---")
print(f"Average Waiting Time: {results_df['waiting_time'].mean():.2f} minutes")
print(f"Maximum Waiting Time: {results_df['waiting_time'].max():.2f} minutes")
print(f"Doctor Utilization:   {utilization:.2f}")


# saving output to file

output_file = os.path.join(script_dir, "output.xlsx")
results_df.to_excel(output_file, index=False)
print(f"\nSaved output to: {output_file}")


# plots


# Waiting Time Distribution
plt.figure(figsize=(8, 5))
plt.hist(results_df["waiting_time"], bins=30)
plt.title("Waiting Time Distribution")
plt.xlabel("Waiting Time (minutes)")
plt.ylabel("Number of Patients")
plt.grid(True)
plt.show()

# Service Time Distribution
plt.figure(figsize=(8, 5))
plt.hist(results_df["service_time"], bins=30)
plt.title("Service Time Distribution")
plt.xlabel("Service Time (minutes)")
plt.ylabel("Number of Patients")
plt.grid(True)
plt.show()

# Queue Length Over Time
plt.figure(figsize=(10, 5))
plt.plot(monitor.timestamps, monitor.queue_length)
plt.title("Queue Length Over Time")
plt.xlabel("Time (minutes)")
plt.ylabel("Queue Length")
plt.grid(True)
plt.show()

# System Load Over Time
plt.figure(figsize=(10, 5))
plt.step(monitor.timestamps, monitor.queue_length, where="post")
plt.title("System Load Over Time (Proxy for Load)")
plt.xlabel("Time (minutes)")
plt.ylabel("Queue Length")
plt.grid(True)
plt.show()

# Gantt Chart
plt.figure(figsize=(10, 8))
for i, row in results_df.iterrows():
    plt.hlines(i, row["start_service"], row["end_service"], linewidth=2)
plt.title("Patient Service Timeline (Gantt Chart)")
plt.xlabel("Time (minutes)")
plt.ylabel("Patient ID")
plt.grid(True)
plt.show()
