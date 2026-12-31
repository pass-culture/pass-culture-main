import logging
import os
import os.path
import signal
import subprocess
import sys
import threading
import time
import traceback
from argparse import ArgumentParser
from argparse import Namespace
from argparse import RawTextHelpFormatter
from configparser import ConfigParser
from dataclasses import dataclass
from multiprocessing import Process
from multiprocessing import Queue


### common ###


local_data = threading.local()


@dataclass
class Task:
    name: str
    path: str
    language: str
    arguments: dict[str, str]
    dependencies: list[str]
    removes: str

    def __hash__(self) -> int:
        # a task's unique identifier is it's name
        return hash(self.name)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.name == other.name
        if isinstance(other, str):
            return self.name == other
        return False


def configure_logger(name: str) -> None:
    logging.basicConfig(level=logging.INFO)
    local_data.logger = logging.getLogger(name)


### main process ###


def get_argument_parser() -> ArgumentParser:
    parser = ArgumentParser(
        prog="staging anonymizer",
        description="Anonymize a production database for staging",
        epilog="""The exit code ar built as follow:
0: ok
1: something enexpected went wrong
2: there is an error in tasks definition
3: there is an error in dependancy resolution
4: a task failed
""",
        formatter_class=RawTextHelpFormatter,
    )
    parser.add_argument(
        "-p",
        "--proc_count",
        help="Number of workers to use for database anonymization (default: 4)",
        type=int,
        default=4,
    )
    parser.add_argument("-d", "--database_url", help="Url of the database to anonymize", default="")
    parser.add_argument("--dry_run", help="Only check dependency tree", action="store_true", default=False)
    parser.add_argument(
        "-t", "--tasks_directory", help="Directory containing the anonymization tasks", default="./tasks"
    )
    return parser


def create_workers(worker_count: int, worker_kwargs: dict) -> list[Process]:
    workers = []
    for i in range(worker_count):
        workers.append(Process(target=worker, kwargs={"name": f"WORKER-{i}"} | worker_kwargs))

    for thread in workers:
        thread.start()

    local_data.logger.info(f"{len(workers)} workers created")
    return workers


def delete_workers(workers: list[Process]) -> None:
    for worker in workers:
        if worker.pid:
            os.kill(worker.pid, signal.Signals.SIGTERM)

    for worker in workers:
        worker.join()

    local_data.logger.info(f"{len(workers)} workers joined")


def get_language_from_configuration(config: ConfigParser, module_path: str, module_name: str) -> tuple[str, str, dict]:
    arguments: dict[str, str] = {}
    language = config.get("configuration", "language")
    if language == "python":
        executable_path = f"{module_path}/main.py"
        if "arguments" in config.sections():
            arguments |= config["arguments"]
    elif language == "sql":
        executable_path = f"{module_path}/main.sql"
    else:
        local_data.logger.error(f'Invalid configuration for module {module_name}: language must be "python" or "sql"')
        sys.exit(2)

    if not os.path.isfile(executable_path):
        local_data.logger.error(
            f"Invalid configuration for module {module_name}: executable not found at {executable_path}"
        )
        sys.exit(2)

    return language, executable_path, arguments


def populate_dependencies_for_removers(tasks: list[Task]) -> None:
    for task in tasks:
        if not task.removes:
            continue
        for other_task in tasks:
            if task.removes in other_task.dependencies:
                task.dependencies.append(other_task.name)
        task.dependencies.append(task.removes)


def load_tasks(tasks_directory_path: str) -> list[Task]:
    if not tasks_directory_path.endswith("/"):
        tasks_directory_path += "/"

    tasks = []
    for module_name in os.listdir(tasks_directory_path):
        if module_name.startswith("."):
            # ignore the fucking .DS_Store crap
            continue

        module_path = tasks_directory_path + module_name
        ini_file_path = f"{module_path}/meta.ini"
        config = ConfigParser()
        config.read(ini_file_path)

        if "configuration" not in config.sections():
            local_data.logger.error(
                f'Invalid configuration for module {module_name}: "configuration" section not present in meta.ini'
            )
            sys.exit(2)

        if not config.getboolean("configuration", "is_active"):
            local_data.logger.info(f"ignoring inactive module {module_name}")
            continue

        removes = config.get("configuration", "removes", fallback="")
        raw_dependencies = config.get("configuration", "dependencies", fallback="").strip()
        dependencies = [dep for dep in (s.strip() for s in raw_dependencies.split(",")) if dep]
        language, executable_path, arguments = get_language_from_configuration(config, module_path, module_name)

        tasks.append(
            Task(
                name=module_name,
                path=executable_path,
                language=language,
                arguments=arguments,
                dependencies=dependencies,
                removes=removes,
            )
        )

    populate_dependencies_for_removers(tasks)
    local_data.logger.info(f"Loaded {len(tasks)} tasks")
    return tasks


def resolve_tasks(tasks: list[Task], done_tasks: set[Task], pending_tasks: set[Task]) -> list[Task]:
    todo_tasks = []
    for task in tasks:
        if task in done_tasks or task in pending_tasks:
            continue
        for dependency in task.dependencies:
            if dependency not in done_tasks:
                # if a dependancie is not met break
                break
        else:
            # if no break all the dependencies are met
            todo_tasks.append(task)
    return todo_tasks


def dry_run(tasks: list[Task]) -> None:
    done_tasks: set[Task] = set()
    errors = []
    tasks_set = set(tasks)

    # check all dependencies exists
    for task in tasks:
        for dependency in task.dependencies:
            if dependency not in tasks_set:
                errors.append(f"Invalid configuration, dependency {dependency} of task {task.name} does not exists")

    # simulate a run
    while len(done_tasks) != len(tasks):
        to_do = resolve_tasks(tasks, done_tasks, set())
        if not to_do:
            in_error = ", ".join([t.name for t in tasks if t not in done_tasks])
            errors.append(f"Invalid configuration, the following tasks's dependencies cannot be met {in_error}")
            break

        done_tasks = done_tasks.union(to_do)

    if errors:
        for error in errors:
            local_data.logger.error(error)
        sys.exit(3)

    local_data.logger.info("Dependencies ok")


def do_tasks(tasks: list[Task], task_queue: Queue, response_queue: Queue) -> None:
    done_tasks: set[Task] = set()
    pending_tasks: set[Task] = set()
    while len(done_tasks) != len(tasks):
        for task in resolve_tasks(tasks, done_tasks, pending_tasks):
            task_queue.put(task)
            pending_tasks.add(task)

        task, success = response_queue.get()
        if not success:
            delete_workers(local_data.workers)
            local_data.logger.error(f"Error while executing {task.name}")
            sys.exit(4)
        done_tasks.add(task)
        pending_tasks.remove(task)


def main(arguments: Namespace) -> None:
    start = time.time()
    configure_logger("MAIN")
    tasks = load_tasks(arguments.tasks_directory)
    dry_run(tasks)

    if not arguments.dry_run:
        task_queue: Queue[Task] = Queue()
        response_queue: Queue[tuple[Task, bool]] = Queue()
        worker_kwargs = {
            "task_queue": task_queue,
            "response_queue": response_queue,
            "database_url": arguments.database_url,
        }
        local_data.workers = create_workers(arguments.proc_count, worker_kwargs)
        do_tasks(tasks, task_queue, response_queue)
        delete_workers(local_data.workers)
        local_data.logger.info(f"The database was sucessfully anonymized after {time.time() - start}s")


### worker processes ###
def get_file_content(path: str) -> str:
    with open(path, "r") as fp:
        return fp.read()


def get_python_environment(**kwargs: dict[str, str]) -> dict:
    env = os.environ.copy()
    return env | kwargs


def worker(name: str, task_queue: Queue, response_queue: Queue, database_url: str) -> None:
    # lazy import to not need an external dependendcy for the dry run
    # import both psycopg2 and psycopg3 to be widly compatible
    try:
        import psycopg
    except ImportError:
        import psycopg2 as psycopg  # type: ignore[no-redef]

    configure_logger(name)
    local_data.logger.info("started")
    with psycopg.connect(database_url) as connection:
        while True:
            task = task_queue.get()
            local_data.logger.info(f"Starting task {task.name}")
            start = time.time()

            try:
                if task.language == "sql":
                    with connection.cursor() as cursor:
                        cursor.execute(get_file_content(task.path))
                    connection.commit()
                    success = True
                elif task.language == "python":
                    result = subprocess.run(sys.executable, task.path, env=get_python_environment(), check=False)
                    success = result.returncode == 0
            except Exception:
                local_data.logger.warning(f"error on task {task.name} \n {traceback.format_exc()}")
                success = False

            if success:
                local_data.logger.info(f"Finished task {task.name} after {time.time() - start}s")
            else:
                local_data.logger.info(f"Finished task {task.name} after {time.time() - start}s")
            response_queue.put((task, success))
            if not success:
                return


if __name__ == "__main__":
    parser = get_argument_parser()
    main(parser.parse_args())
