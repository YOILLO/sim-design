import heapq
import random
import numpy as np
from collections import defaultdict
import matplotlib.pyplot as plt


class Task:
    def __init__(self, task_id, hours, priority, dependencies, category,
                 risk_factor=0.2, risk_impact=0.5, testing_task=False,
                 test_failure_rate=0.0, rework_stage=None):
        self.id = task_id
        self.planned_hours = hours
        self.actual_hours = hours
        self.remaining_hours = hours
        self.priority = priority
        self.dependencies = dependencies
        self.category = category
        self.started = False
        self.completed = False
        self.start_time = None
        self.end_time = None
        self.risk_factor = risk_factor
        self.risk_impact = risk_impact
        self.testing_task = testing_task
        self.interrupted = False
        self.context_switch_penalty = 0
        self.test_failure_rate = test_failure_rate
        self.rework_stage = rework_stage
        self.test_attempts = 0
        self.rework_count = 0
        self.assigned_developer = None  


    def apply_stochastic_effect(self):
        variation = np.random.lognormal(mean=0, sigma=0.15)
        self.actual_hours = max(self.planned_hours * 0.7,
                                min(self.planned_hours * 1.5,
                                    self.planned_hours * (1 + variation)))
        self.remaining_hours = self.actual_hours


    def apply_risk_event(self):
        if random.random() < self.risk_factor:
            impact = 1 + random.random() * self.risk_impact
            self.remaining_hours *= impact
            return True
        return False


    def apply_context_switch(self):
        penalty = self.remaining_hours * 0.15
        self.context_switch_penalty += penalty
        self.remaining_hours += penalty
        self.interrupted = True


    def run_test(self):
        self.test_attempts += 1
        if random.random() < self.test_failure_rate:
            return False  
        return True  



class Developer:
    def __init__(self, dev_id, name, skills):
        self.id = dev_id
        self.name = name
        self.skills = skills
        self.current_task = None
        self.free = True
        self.task_start_time = None
        self.work_history = []
        self.idle_history = []
        self.current_idle_start = 0
        self.interruptions = 0


    def start_task(self, task, start_time):
        self.current_task = task
        self.free = False
        self.task_start_time = start_time
        task.started = True
        task.start_time = start_time
        task.assigned_developer = self.id  


        if self.current_idle_start is not None:
            self.idle_history.append((self.current_idle_start, start_time))
            self.current_idle_start = None


        self.work_history.append((start_time, task))


    def interrupt(self, current_time):
        if not self.current_task:
            return None


        worked_time = current_time - self.task_start_time
        self.current_task.remaining_hours -= worked_time
        self.current_task.apply_context_switch()


        interrupted_task = self.current_task
        self.current_task = None
        self.free = True
        self.current_idle_start = current_time
        self.interruptions += 1


        return interrupted_task


    def finish_task(self, finish_time):
        if not self.current_task:
            return None  


        task = self.current_task
        task.end_time = finish_time
        task.completed = True
        task.remaining_hours = 0


        self.current_task = None
        self.free = True
        self.current_idle_start = finish_time


        return task



class ProjectSimulator:
    def __init__(self, tasks, developers, max_testing_tasks=1, testing_phase=False):
        self.tasks = tasks
        self.developers = developers
        self.current_time = 0
        self.completed = set()
        self.ready_queue = []
        self.events = []
        self.history = []
        self.dep_count = {}
        self.children = defaultdict(list)
        self.task_details = {task.id: task for task in tasks}
        self.task_developer = {}
        self.max_testing_tasks = max_testing_tasks
        self.current_testing_tasks = 0
        self.interrupt_probability = 0.02
        self.testing_start_time = None
        self.testing_phase = testing_phase
        self.testing_completed = False
        self.rework_queue = []


        
        for task in tasks:
            self.dep_count[task.id] = len(task.dependencies)
            for dep in task.dependencies:
                self.children[dep].append(task.id)


        
        for task in tasks:
            task.apply_stochastic_effect()


        
        for dev in self.developers:
            dev.current_idle_start = 0


    def simulate(self):
        
        for task in self.tasks:
            if self.dep_count[task.id] == 0:
                heapq.heappush(self.ready_queue,
                               (task.priority, task.actual_hours, task.id, task.category))


        
        while (self.ready_queue or self.events or self.rework_queue) and not self.testing_completed:
            
            self.process_rework()


            
            self.assign_tasks()


            
            if self.events:
                event_time, event_type, event_data = heapq.heappop(self.events)
                self.current_time = event_time


                if event_type == "finish_task":
                    self.handle_task_completion(event_data)


            
            if self.testing_start_time is None and any(t.completed for t in self.tasks if t.testing_task):
                self.testing_start_time = self.current_time


            
            if self.testing_phase and self.check_testing_completed():
                self.testing_completed = True
                break


        
        for dev in self.developers:
            if dev.current_idle_start is not None:
                dev.idle_history.append((dev.current_idle_start, self.current_time))
                dev.current_idle_start = None


        return self.current_time


    def process_rework(self):
        """Обработка задач, возвращенных на доработку"""
        while self.rework_queue:
            task_id = self.rework_queue.pop(0)
            task = self.task_details[task_id]
            task.completed = False
            task.started = False
            task.start_time = None
            task.end_time = None
            task.rework_count += 1
            task.assigned_developer = None  


            
            task.remaining_hours = task.planned_hours * (1 + 0.2 * task.rework_count)


            
            heapq.heappush(self.ready_queue,
                           (task.priority, task.remaining_hours, task.id, task.category))


            self.history.append((self.current_time, "rework", task.id, task.category, None))


    def assign_tasks(self):
        free_devs = [dev for dev in self.developers if dev.free]
        if not free_devs or (not self.ready_queue and not self.rework_queue):
            return


        temp_tasks = []


        
        while self.ready_queue and free_devs:
            priority, hours, task_id, category = heapq.heappop(self.ready_queue)
            task = self.task_details[task_id]


            
            if task.testing_task and self.current_testing_tasks >= self.max_testing_tasks:
                temp_tasks.append((priority, hours, task_id, category))
                continue


            suitable_devs = [dev for dev in free_devs if category in dev.skills]


            if suitable_devs:
                developer = random.choice(suitable_devs)
                developer.start_task(task, self.current_time)
                self.history.append((self.current_time, "start", task_id, task.category, developer.id))
                self.task_developer[task_id] = developer.id


                
                finish_time = self.current_time + task.remaining_hours
                heapq.heappush(self.events, (finish_time, "finish_task", task_id))


                
                if task.testing_task:
                    self.current_testing_tasks += 1


                free_devs.remove(developer)
            else:
                temp_tasks.append((priority, hours, task_id, category))


        
        for task in temp_tasks:
            heapq.heappush(self.ready_queue, task)


    def handle_task_completion(self, task_id):
        
        if task_id not in self.task_details:
            return


        task = self.task_details[task_id]


        
        if task.assigned_developer is None:
            return


        developer_id = task.assigned_developer
        developer = next((dev for dev in self.developers if dev.id == developer_id), None)


        
        if not developer or not developer.current_task or developer.current_task.id != task_id:
            return


        
        if task.testing_task and task.test_failure_rate > 0:
            test_passed = task.run_test()
            if not test_passed:
                self.handle_test_failure(task)
                return


        task.completed = True
        self.completed.add(task_id)


        
        developer.finish_task(self.current_time)
        task.assigned_developer = None  


        
        if task.testing_task:
            self.current_testing_tasks -= 1


        
        for child_id in self.children[task_id]:
            self.dep_count[child_id] -= 1
            if self.dep_count[child_id] == 0:
                child = self.task_details[child_id]
                heapq.heappush(self.ready_queue,
                               (child.priority, child.actual_hours, child.id, child.category))


        
        next_check = self.current_time + 1
        heapq.heappush(self.events, (next_check, "check_interrupts", None))


    def handle_test_failure(self, task):
        """Обработка неудачного тестирования"""
        self.history.append((self.current_time, "test_fail", task.id, task.category, None))


        
        if task.assigned_developer:
            developer_id = task.assigned_developer
            developer = next((dev for dev in self.developers if dev.id == developer_id), None)
            if developer:
                developer.finish_task(self.current_time)
            task.assigned_developer = None


        
        if task.testing_task:
            self.current_testing_tasks -= 1


        
        if task.rework_stage:
            self.rework_queue.append(task.rework_stage)
            self.history.append((self.current_time, "return_to_stage", task.rework_stage, "Rework", None))


    def handle_interrupt_check(self):
        for developer in self.developers:
            if not developer.free and random.random() < self.interrupt_probability:
                task = developer.interrupt(self.current_time)
                self.history.append((self.current_time, "interrupt", task.id, task.category, developer.id))
                heapq.heappush(self.ready_queue,
                               (task.priority, task.remaining_hours, task.id, task.category))
                if task.testing_task:
                    self.current_testing_tasks -= 1
                task.assigned_developer = None  


        next_check = self.current_time + 1
        heapq.heappush(self.events, (next_check, "check_interrupts", None))


    def check_testing_completed(self):
        """Проверка завершения всех тестовых задач"""
        testing_tasks = [t for t in self.tasks if t.testing_task]
        return all(t.completed for t in testing_tasks)


    def get_report(self):
        completed_tasks = [t for t in self.tasks if t.completed]
        rework_tasks = [t for t in self.tasks if t.rework_count > 0]


        
        category_stats = defaultdict(lambda: {'count': 0, 'planned': 0, 'actual': 0, 'interruptions': 0, 'rework': 0})
        for task in completed_tasks:
            cat = task.category
            category_stats[cat]['count'] += 1
            category_stats[cat]['planned'] += task.planned_hours
            category_stats[cat]['actual'] += task.actual_hours + task.context_switch_penalty
            category_stats[cat]['interruptions'] += 1 if task.interrupted else 0
            category_stats[cat]['rework'] += task.rework_count


        
        dev_stats = []
        for dev in self.developers:
            idle_time = sum(end - start for start, end in dev.idle_history)
            work_time = self.current_time - idle_time
            efficiency = work_time / self.current_time * 100 if self.current_time > 0 else 0


            completed = [t.id for t in completed_tasks if t.id in [task[1].id for task in dev.work_history]]


            dev_stats.append({
                'name': dev.name,
                'skills': dev.skills,
                'idle_time': idle_time,
                'work_time': work_time,
                'efficiency': efficiency,
                'tasks_completed': completed,
                'interruptions': dev.interruptions
            })


        
        report = f"Общее время разработки: {self.current_time:.2f} часов\n"
        if self.testing_start_time is not None:
            report += f"Тестирование начато в: {self.testing_start_time:.2f} часов\n"
        if self.testing_completed:
            report += f"Тестирование завершено в: {self.current_time:.2f} часов\n"


        report += f"Всего возвратов на доработку: {len(rework_tasks)} задач\n\n"


        report += "Статистика по категориям:\n"
        for category, stats in category_stats.items():
            delay = stats['actual'] - stats['planned']
            report += (f"- {category}: {stats['count']} задач, "
                       f"Планируемое время: {stats['planned']:.1f}ч, "
                       f"Фактическое время: {stats['actual']:.1f}ч, "
                       f"Задержка: {delay:.1f}ч, "
                       f"Прерывания: {stats['interruptions']}, "
                       f"Возвратов: {stats['rework']}\n")


        report += "\nСтатистика по разработчикам:\n"
        for stats in dev_stats:
            report += (f"\n{stats['name']} ({', '.join(stats['skills'])}:\n"
                       f"- Эффективность: {stats['efficiency']:.1f}% "
                       f"(работа: {stats['work_time']:.1f}ч, простой: {stats['idle_time']:.1f}ч)\n"
                       f"- Прерываний: {stats['interruptions']}\n"
                       f"- Задач завершено: {len(stats['tasks_completed'])}\n")


        report += "\nХронология событий:\n"
        for event in sorted(self.history, key=lambda x: x[0]):
            time, action, task_id, category, dev_id = event
            task = self.task_details.get(task_id, None)
            hours = task.planned_hours if task else "N/A"


            if dev_id:
                dev = next((dev for dev in self.developers if dev.id == dev_id), None)
                dev_name = dev.name if dev else "Unknown"
            else:
                dev_name = "System"


            if action == "rework":
                report += (f"[{time:.2f}] Возврат на доработку: {task_id} ({category})\n")
            elif action == "test_fail":
                report += (f"[{time:.2f}] Тест провален: {task_id} ({category})\n")
            elif action == "return_to_stage":
                report += (f"[{time:.2f}] Возврат на этап: {task_id}\n")
            else:
                report += (f"[{time:.2f}] {action} задачи {task_id} ({category}, {hours}ч) "
                           f"разработчиком {dev_name}\n")


        return report


    def plot_workload(self):
        plt.figure(figsize=(12, 8))


        for i, dev in enumerate(self.developers):
            work_periods = []
            for start, task in dev.work_history:
                if task.end_time:  
                    work_periods.append((start, task.end_time - start))


            if work_periods:
                plt.broken_barh(work_periods, (i - 0.4, 0.8), facecolors='tab:blue')


            idle_periods = [(start, end - start) for start, end in dev.idle_history if end > start]
            if idle_periods:
                plt.broken_barh(idle_periods, (i - 0.4, 0.8), facecolors='tab:red', alpha=0.3)


        plt.yticks(range(len(self.developers)), [dev.name for dev in self.developers])
        plt.xlabel('Время (часы)')
        plt.ylabel('Разработчики')
        plt.title('Загрузка разработчиков')
        plt.grid(True)
        plt.show()



tasks = [
    
    
    
    {
        "id": "REQ-1",
        "name": "Анализ функциональных требований",
        "hours": 20,
        "priority": 1,
        "dependencies": [],
        "category": "Документация"
    },
    {
        "id": "REQ-2",
        "name": "Анализ нефункциональных требований",
        "hours": 15,
        "priority": 1,
        "dependencies": ["REQ-1"],
        "category": "Документация"
    },


    
    
    
    {
        "id": "DES-1",
        "name": "Архитектура системы генерации лабиринтов",
        "hours": 20,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация"
    },
    {
        "id": "DES-2",
        "name": "Проектирование алгоритмов движения",
        "hours": 25,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация"
    },
    {
        "id": "DES-3",
        "name": "Дизайн системы визуализации",
        "hours": 18,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация"
    },
    {
        "id": "DES-4",
        "name": "Проектирование GUI",
        "hours": 15,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация"
    },
    {
        "id": "DES-5",
        "name": "Аппаратная архитектура робота",
        "hours": 25,
        "priority": 1,
        "dependencies": ["REQ-2"],
        "category": "Документация"
    },


    
    
    
    
    {
        "id": "IMP-1.1.1",
        "name": "Ядро генератора ортогональных лабиринтов",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-1"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.1.2",
        "name": "Поддержка шестиугольных лабиринтов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-1.1.1"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.1.3",
        "name": "Интеграция параметра 'Размер'",
        "hours": 10,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.1.4",
        "name": "Реализация параметра 'Сложность'",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.2.1",
        "name": "Парсер JSON для загрузки лабиринтов",
        "hours": 15,
        "priority": 2,
        "dependencies": ["IMP-1.1.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.2.2",
        "name": "Парсер CSV для загрузки лабиринтов",
        "hours": 12,
        "priority": 2,
        "dependencies": ["IMP-1.1.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-1.2.3",
        "name": "Валидация загружаемых лабиринтов",
        "hours": 15,
        "priority": 2,
        "dependencies": ["IMP-1.2.1", "IMP-1.2.2"],
        "category": "Программное обеспечение"
    },


    
    {
        "id": "IMP-2.1.1",
        "name": "Алгоритм A* для ортогональных лабиринтов",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-1.1.1", "IMP-1.1.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-2.1.2",
        "name": "Алгоритм A* для шестиугольных лабиринтов",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-1.1.2", "IMP-1.1.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-2.2.1",
        "name": "Модель неизвестной карты для лидара",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-2", "IMP-5.1.1"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-2.2.2",
        "name": "Алгоритм картографирования (Flood Fill)",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-2.2.1"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-2.2.3",
        "name": "Интеграция с моделью робота",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.2", "IMP-5.1.1"],
        "category": "Программное обеспечение"
    },


    
    {
        "id": "IMP-3.1.1",
        "name": "Рендерер лабиринта",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DES-3", "IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3", "IMP-1.2.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-3.1.2",
        "name": "Визуализация пути робота",
        "hours": 20,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.1.2", "IMP-2.2.3", "IMP-3.1.1"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-3.1.3",
        "name": "Анимация движения с регулируемой скоростью",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-3.1.2"],
        "category": "Программное обеспечение"
    },


    
    {
        "id": "IMP-4.1.1",
        "name": "Каркас приложения",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DES-4"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-4.1.2",
        "name": "Панель управления симуляцией",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-2.1.1", "IMP-2.2.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-4.1.3",
        "name": "Панель параметров лабиринта",
        "hours": 20,
        "priority": 1,
        "dependencies": ["IMP-1.1.3", "IMP-1.1.4", "IMP-1.2.3", "IMP-2.1.1", "IMP-2.2.2"],
        "category": "Программное обеспечение"
    },


    
    {
        "id": "IMP-5.1.1",
        "name": "Моделирование лидара",
        "hours": 30,
        "priority": 1,
        "dependencies": ["DES-5"],
        "category": "Электроника"
    },
    {
        "id": "IMP-5.1.2",
        "name": "Моделирование омниплатформы",
        "hours": 35,
        "priority": 1,
        "dependencies": ["DES-5"],
        "category": "Механика"
    },
    {
        "id": "IMP-5.2.1",
        "name": "Связь GUI-робот (WebSockets)",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-2.1.1", "IMP-2.2.2", "IMP-5.1.1", "IMP-5.1.2"],
        "category": "Электроника"
    },


    
    {
        "id": "IMP-6.1.1",
        "name": "Интеграция с виртуальным роботом",
        "hours": 15,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-5.1.1", "IMP-5.1.2"],
        "category": "Тестирование"
    },
    {
        "id": "IMP-6.1.2",
        "name": "API для физического робота",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-5.2.1"],
        "category": "Тестирование"
    },


    
    {
        "id": "IMP-7.1.1",
        "name": "Оптимизация генератора лабиринтов",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-1.1.1", "IMP-1.1.2", "IMP-1.1.3"],
        "category": "Программное обеспечение"
    },
    {
        "id": "IMP-7.1.2",
        "name": "Оптимизация рендеринга (30 FPS)",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-5.2.1"],
        "category": "Программное обеспечение"
    },


    
    
    
    {
        "id": "TEST-1.1",
        "name": "Тестирование генератора лабиринтов",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-1.1.4", "IMP-1.2.3"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-1.1.1"
    },
    {
        "id": "TEST-2.1",
        "name": "Тестирование алгоритмов A*",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-2.1.2", "IMP-2.2.3"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-2.1.1"
    },
    {
        "id": "TEST-2.2",
        "name": "Тестирование алгоритмов картографирования",
        "hours": 30,
        "priority": 1,
        "dependencies": ["IMP-2.2.3", "IMP-6.1.1"],
        "category": "Тестирование",
        "test_failure_rate": 0.4,
        "rework_stage": "IMP-2.2.1"
    },
    {
        "id": "TEST-3.1",
        "name": "Тестирование симуляции и визуализации",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-3.1.3", "IMP-6.1.1"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-3.1.1"
    },
    {
        "id": "TEST-4.1",
        "name": "Тестирование пользовательского интерфейса",
        "hours": 25,
        "priority": 1,
        "dependencies": ["IMP-4.1.3", "IMP-6.1.1"],
        "category": "Тестирование",
        "test_failure_rate": 0.2,
        "rework_stage": "IMP-4.1.1"
    },
    {
        "id": "TEST-5.1",
        "name": "Тестирование физической реализации",
        "hours": 40,
        "priority": 1,
        "dependencies": ["IMP-5.2.1", "IMP-6.1.2"],
        "category": "Тестирование",
        "test_failure_rate": 0.4,
        "rework_stage": "IMP-5.1.1"
    },
    {
        "id": "TEST-7.1",
        "name": "Тестирование производительности",
        "hours": 35,
        "priority": 1,
        "dependencies": ["IMP-7.1.1", "IMP-7.1.2"],
        "category": "Тестирование",
        "test_failure_rate": 0.3,
        "rework_stage": "IMP-7.1.1"
    },
    {
        "id": "TEST-INT",
        "name": "Интеграционное тестирование",
        "hours": 50,
        "priority": 1,
        "dependencies": ["TEST-1.1", "TEST-2.1", "TEST-3.1", "TEST-4.1", "TEST-5.1"],
        "category": "Тестирование"
    },
    {
        "id": "TEST-SYS",
        "name": "Системное тестирование",
        "hours": 40,
        "priority": 1,
        "dependencies": ["TEST-INT"],
        "category": "Тестирование"
    },
    
    
    
    {
        "id": "DEPLOY-1",
        "name": "Подготовка финальной документации",
        "hours": 25,
        "priority": 1,
        "dependencies": ["TEST-SYS"],
        "category": "Документация"
    },
    {
        "id": "DEPLOY-2",
        "name": "Развертывание на целевой платформе",
        "hours": 20,
        "priority": 1,
        "dependencies": ["DEPLOY-1"],
        "category": "Внедрение"
    },
    {
        "id": "DEPLOY-3",
        "name": "Приемочные испытания",
        "hours": 15,
        "priority": 1,
        "dependencies": ["DEPLOY-2"],
        "category": "Тестирование"
    }
]


developers = [
    Developer(1, "Инженер", ["Электроника", "Механика"]),
    Developer(2, "Разработчик 1", ["Программное обеспечение", "Тестирование", "Документация", "Внедрение"]),
    Developer(3, "Разработчик 2", ["Программное обеспечение", "Тестирование", "Документация", "Внедрение"]),
]

task_objects = []
for task in tasks:
    testing_task = task["category"] == "Тестирование"
    test_failure_rate = 0.3 if testing_task else 0.0
    rework_stage = task["dependencies"][0] if testing_task and task["dependencies"] else None

    task_obj = Task(
        task_id=task["id"],
        hours=task["hours"],
        priority=task["priority"],
        dependencies=task["dependencies"],
        category=task["category"],
        testing_task=testing_task,
        test_failure_rate=test_failure_rate,
        rework_stage=rework_stage
    )
    task_objects.append(task_obj)


simulator = ProjectSimulator(
    tasks=task_objects,
    developers=developers,
    max_testing_tasks=2,
    testing_phase=True
)
total_time = simulator.simulate()


print("=" * 80)
print(simulator.get_report())
print("=" * 80)

if simulator.testing_start_time is not None:
    print(f"Тестирование началось через: {simulator.testing_start_time:.2f} часов")
print("=" * 80)


simulator.plot_workload()