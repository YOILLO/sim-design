#!/usr/bin/env python3

import logging
import re
from collections import defaultdict
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass, asdict

from jira import JIRA, Issue
from jira.exceptions import JIRAError

from sim import Task, Developer, ProjectSimulator, RealData, TaskType, SchedulingStrategy


@dataclass
class JiraMappingConfig:
    summary_field: str = "summary"
    issuetype_field: str = "issuetype"
    priority_field: str = "priority"
    status_field: str = "status"
    original_estimate_field: str = "timetracking.originalEstimateSeconds"
    remaining_estimate_field: str = "timetracking.remainingEstimateSeconds"
    custom_skills_field: Optional[str] = "customfield_10001"
    custom_risk_factor_field: Optional[str] = "customfield_10002"
    custom_risk_impact_field: Optional[str] = "customfield_10003"
    custom_test_failure_rate_field: Optional[str] = "customfield_10004"
    custom_platform_field: Optional[str] = "customfield_10005"
    custom_model_id_field: Optional[str] = "customfield_10006"
    report_issue_type: str = "Задача"
    report_summary_prefix: str = "[Симуляция] Отчет по проекту"
    dependency_link_types: List[str] = None

    def __post_init__(self):
        if self.dependency_link_types is None:
            self.dependency_link_types = ["Depends on", "Blocks", "Relates"]


class JiraIntegration:
    def __init__(self,
                 server: str,
                 username: str = None,
                 password: str = None,
                 token: str = None,
                 project_key: str = None,
                 jql_filter: str = None,
                 mapping_config: JiraMappingConfig = None,
                 scheduling_strategy: SchedulingStrategy = SchedulingStrategy.PARALLEL,
                 max_validation_tasks: int = 1,
                 max_testing_tasks: int = 1,
                 enable_dynamic_metrics: bool = True,
                 apply_research_corrections: bool = True,
                 logger: logging.Logger = None):
        self.server = server
        self.project_key = project_key
        self.jql_filter = jql_filter
        self.mapping = mapping_config or JiraMappingConfig()
        self.scheduling_strategy = scheduling_strategy
        self.max_validation_tasks = max_validation_tasks
        self.max_testing_tasks = max_testing_tasks
        self.enable_dynamic_metrics = enable_dynamic_metrics
        self.apply_research_corrections = apply_research_corrections

        self.logger = logger or self._setup_logger()

        self.jira = self._connect_jira(server, username, password, token)

        self._issue_links_cache = {}

    def _setup_logger(self) -> logging.Logger:
        logger = logging.getLogger("JiraIntegration")
        logger.setLevel(logging.INFO)
        if not logger.handlers:
            ch = logging.StreamHandler()
            ch.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
            logger.addHandler(ch)
        return logger

    def _connect_jira(self, server: str, username: str = None, password: str = None, token: str = None) -> JIRA:
        options = {'server': server}
        if token:
            self.logger.info("Подключение к Jira с использованием токена")
            return JIRA(server=server, basic_auth=(username, token))
        elif username and password:
            self.logger.info("Подключение к Jira с использованием логина/пароля")
            return JIRA(server=server, basic_auth=(username, password))
        else:
            raise ValueError("Необходимо указать либо token, либо username+password")

    def _build_jql(self) -> str:
        if self.jql_filter:
            return self.jql_filter
        if self.project_key:
            return f"project = {self.project_key}"
        raise ValueError("Не задан ни project_key, ни jql_filter")

    def _get_issue_links(self, issue: Issue) -> List[Tuple[str, str]]:
        links = []
        if not hasattr(issue.fields, 'issuelinks'):
            return links
        for link in issue.fields.issuelinks:
            link_type = None
            target_key = None
            if hasattr(link, 'type'):
                link_type = link.type.name
            if hasattr(link, 'outwardIssue'):
                target_key = link.outwardIssue.key
            elif hasattr(link, 'inwardIssue'):
                target_key = link.inwardIssue.key
            if link_type and target_key:
                links.append((link_type, target_key))
        return links

    def _parse_duration_seconds(self, value: Any) -> Optional[float]:
        if value is None:
            return None
        try:
            if isinstance(value, (int, float)):
                seconds = value
            elif isinstance(value, str):
                match = re.search(r'(\d+(?:\.\d+)?)', value)
                if match:
                    seconds = float(match.group(1))
                else:
                    seconds = 0.0
            else:
                seconds = 0.0
            return seconds / 3600.0
        except Exception:
            return None

    def _get_category_from_issue(self, issue: Issue) -> str:
        if self.mapping.custom_skills_field:
            skills = getattr(issue.fields, self.mapping.custom_skills_field, None)
            if skills and isinstance(skills, str):
                return skills
            elif skills and isinstance(skills, list) and len(skills) > 0:
                return skills[0]

        if hasattr(issue.fields, 'components') and issue.fields.components:
            return issue.fields.components[0].name

        issue_type = issue.fields.issuetype.name.lower()
        if 'bug' in issue_type:
            return "Тестирование"
        elif 'task' in issue_type or 'story' in issue_type:
            return "Программное обеспечение"
        else:
            return "Документация"

    def _determine_task_type(self, issue: Issue, category: str) -> TaskType:
        issue_type = issue.fields.issuetype.name.lower()
        if 'test' in issue_type or category == "Тестирование" or 'тест' in issue_type:
            return TaskType.TESTING
        if 'verification' in issue_type or 'верификация' in issue_type:
            return TaskType.VERIFICATION
        if 'model' in issue_type or 'модель' in issue_type:
            return TaskType.MODEL
        if 'codegen' in issue_type or 'генерация кода' in issue_type:
            return TaskType.CODE_GEN
        if 'integration' in issue_type or 'интеграция' in issue_type:
            return TaskType.INTEGRATION
        if 'deploy' in issue_type or 'развертывание' in issue_type:
            return TaskType.DEPLOYMENT
        return TaskType.REGULAR

    def _get_priority_number(self, issue: Issue) -> int:
        priority = getattr(issue.fields, 'priority', None)
        if priority:
            name = priority.name.lower()
            mapping = {
                'highest': 1, 'p0': 1, 'p1': 2, 'high': 2,
                'p2': 3, 'medium': 3, 'normal': 3,
                'p3': 4, 'low': 4, 'lowest': 5
            }
            for key, val in mapping.items():
                if key in name:
                    return val
        return 3

    def _extract_dependencies(self, issue: Issue) -> List[str]:
        deps = []
        links = self._get_issue_links(issue)
        for link_type, target_key in links:
            if any(dep_type.lower() in link_type.lower() for dep_type in self.mapping.dependency_link_types):
                deps.append(target_key)
        if hasattr(issue.fields, 'parent') and issue.fields.parent:
            deps.append(issue.fields.parent.key)
        return deps

    def _get_worklog_hours(self, issue: Issue) -> float:
        total_seconds = 0
        try:
            worklogs = self.jira.worklogs(issue)
            for wl in worklogs:
                total_seconds += wl.timeSpentSeconds
        except JIRAError as e:
            self.logger.warning(f"Не удалось получить worklog для {issue.key}: {e}")
        return total_seconds / 3600.0

    def _calculate_rework_count(self, issue: Issue) -> int:
        rework_count = 0
        try:
            history = self.jira.issue(issue.key, expand='changelog').changelog
            for hist in history.histories:
                for item in hist.items:
                    if item.field == 'status':
                        if 'reopen' in item.toString.lower() or 'возврат' in item.toString.lower():
                            rework_count += 1
                        if 'closed' in item.fromString.lower() and 'in progress' in item.toString.lower():
                            rework_count += 1
        except JIRAError:
            pass
        return rework_count

    def _get_risk_occurred(self, issue: Issue, actual_hours: float, planned_hours: float) -> Tuple[bool, float]:
        if planned_hours <= 0:
            return False, 0.0
        ratio = actual_hours / planned_hours
        if ratio > 1.5:
            impact = (actual_hours - planned_hours) / planned_hours
            return True, min(impact, 2.0)
        return False, 0.0

    def _get_interrupted(self, issue: Issue) -> bool:
        return self._calculate_rework_count(issue) > 2

    def get_tasks_from_jira(self) -> List[Task]:
        jql = self._build_jql()
        self.logger.info(f"Выполняется JQL запрос: {jql}")
        tasks = []
        start_at = 0
        max_results = 100
        total_issues = 0

        while True:
            try:
                issues = self.jira.search_issues(jql, startAt=start_at, maxResults=max_results,
                                                 fields='summary,issuetype,priority,status,timetracking,'
                                                        'components,parent,issuelinks,worklog,'
                                                        f'{self.mapping.custom_skills_field or ""},'
                                                        f'{self.mapping.custom_risk_factor_field or ""},'
                                                        f'{self.mapping.custom_risk_impact_field or ""},'
                                                        f'{self.mapping.custom_test_failure_rate_field or ""},'
                                                        f'{self.mapping.custom_platform_field or ""},'
                                                        f'{self.mapping.custom_model_id_field or ""}')
            except JIRAError as e:
                self.logger.error(f"Ошибка при выполнении JQL: {e}")
                break

            if not issues:
                break

            total_issues += len(issues)
            for issue in issues:
                try:
                    planned_hours = self._parse_duration_seconds(issue.fields.timetracking.originalEstimateSeconds) \
                        if hasattr(issue.fields, 'timetracking') else 0.0
                    if planned_hours is None or planned_hours <= 0:
                        planned_hours = 1.0

                    category = self._get_category_from_issue(issue)

                    task_type = self._determine_task_type(issue, category)

                    priority = self._get_priority_number(issue)

                    dependencies = self._extract_dependencies(issue)

                    platform = None
                    if self.mapping.custom_platform_field:
                        platform = getattr(issue.fields, self.mapping.custom_platform_field, None)
                        if platform and isinstance(platform, str):
                            platform = platform
                        elif platform and isinstance(platform, list):
                            platform = platform[0] if platform else None

                    model_id = None
                    if self.mapping.custom_model_id_field:
                        model_id = getattr(issue.fields, self.mapping.custom_model_id_field, None)

                    risk_factor = 0.2
                    if self.mapping.custom_risk_factor_field:
                        rf = getattr(issue.fields, self.mapping.custom_risk_factor_field, None)
                        if rf is not None:
                            try:
                                risk_factor = float(rf)
                            except (ValueError, TypeError):
                                pass

                    risk_impact = 0.5
                    if self.mapping.custom_risk_impact_field:
                        ri = getattr(issue.fields, self.mapping.custom_risk_impact_field, None)
                        if ri is not None:
                            try:
                                risk_impact = float(ri)
                            except (ValueError, TypeError):
                                pass

                    test_failure_rate = 0.0
                    if task_type == TaskType.TESTING and self.mapping.custom_test_failure_rate_field:
                        tfr = getattr(issue.fields, self.mapping.custom_test_failure_rate_field, None)
                        if tfr is not None:
                            try:
                                test_failure_rate = float(tfr)
                            except (ValueError, TypeError):
                                test_failure_rate = 0.3

                    rework_targets = []
                    for link_type, target_key in self._get_issue_links(issue):
                        if 'test' in link_type.lower() or 'проверяет' in link_type.lower():
                            rework_targets.append(target_key)

                    task = Task(
                        task_id=issue.key,
                        name=issue.fields.summary,
                        hours=planned_hours,
                        priority=priority,
                        dependencies=dependencies,
                        category=category,
                        task_type=task_type,
                        model_id=model_id,
                        platform=platform,
                        risk_factor=risk_factor,
                        risk_impact=risk_impact,
                        test_failure_rate=test_failure_rate,
                        rework_targets=rework_targets
                    )
                    tasks.append(task)

                except Exception as e:
                    self.logger.error(f"Ошибка при обработке задачи {issue.key}: {e}")
                    continue

            if len(issues) < max_results:
                break
            start_at += max_results

        self.logger.info(f"Извлечено задач: {len(tasks)} из {total_issues} тикетов")
        return tasks

    def get_developers_from_jira(self) -> List[Developer]:
        jql = self._build_jql()
        self.logger.info(f"Извлечение разработчиков из JQL: {jql}")
        dev_map = {}

        start_at = 0
        max_results = 100
        while True:
            try:
                issues = self.jira.search_issues(jql, startAt=start_at, maxResults=max_results,
                                                 fields='assignee,summary,components')
            except JIRAError as e:
                self.logger.error(f"Ошибка при поиске задач для разработчиков: {e}")
                break

            if not issues:
                break

            for issue in issues:
                assignee = issue.fields.assignee
                if assignee and assignee.accountId:
                    account_id = assignee.accountId
                    if account_id not in dev_map:
                        name = assignee.displayName or assignee.name or f"Developer_{account_id[:8]}"
                        dev_map[account_id] = Developer(
                            dev_id=hash(account_id) % 10000,
                            name=name,
                            skills=[]
                        )
                    category = self._get_category_from_issue(issue)
                    dev = dev_map[account_id]
                    if category not in dev.skills:
                        dev.skills.append(category)
            if len(issues) < max_results:
                break
            start_at += max_results

        developers = list(dev_map.values())
        if not developers:
            self.logger.warning("Не найдено назначенных разработчиков. Создаются дефолтные.")
            developers = [
                Developer(1, "Инженер", ["Электроника", "Механика"]),
                Developer(2, "Разработчик 1", ["Программное обеспечение", "Тестирование"]),
                Developer(3, "Разработчик 2", ["Программное обеспечение", "Тестирование"]),
            ]
        else:
            for dev in developers:
                if not dev.skills:
                    dev.skills = ["Программное обеспечение"]

        self.logger.info(f"Извлечено разработчиков: {len(developers)}")
        return developers

    def get_real_data_from_jira(self, tasks: List[Task]) -> Dict[str, RealData]:
        real_data_map = {}
        for task in tasks:
            try:
                issue = self.jira.issue(task.id, fields='timetracking,status,worklog,changelog')
                actual_hours = self._get_worklog_hours(issue)
                if actual_hours == 0:
                    actual_hours = None

                test_passed = None
                if task.is_testing_task:
                    status = issue.fields.status.name.lower()
                    test_passed = ('passed' in status or 'успешно' in status or 'closed' in status) \
                                  and 'failed' not in status and 'провал' not in status

                planned = task.planned_hours
                risk_occurred = None
                risk_impact_val = None
                if actual_hours is not None and planned > 0:
                    risk_occurred, risk_impact_val = self._get_risk_occurred(issue, actual_hours, planned)

                rework_count = self._calculate_rework_count(issue)

                interrupted = self._get_interrupted(issue)

                real_data = RealData(
                    task_id=task.id,
                    actual_hours=actual_hours,
                    test_passed=test_passed,
                    risk_occurred=risk_occurred,
                    risk_impact=risk_impact_val,
                    rework_count=rework_count,
                    interrupted=interrupted
                )
                real_data_map[task.id] = real_data

            except JIRAError as e:
                self.logger.warning(f"Не удалось получить реальные данные для {task.id}: {e}")
                real_data_map[task.id] = RealData(task.id)
            except Exception as e:
                self.logger.error(f"Ошибка при обработке реальных данных для {task.id}: {e}")

        return real_data_map

    def run_simulation(self, tasks: List[Task] = None, developers: List[Developer] = None,
                       real_data: Dict[str, RealData] = None) -> ProjectSimulator:
        if tasks is None:
            tasks = self.get_tasks_from_jira()
        if developers is None:
            developers = self.get_developers_from_jira()
        if real_data is None:
            real_data = self.get_real_data_from_jira(tasks)

        simulator = ProjectSimulator(
            tasks=tasks,
            developers=developers,
            real_data=real_data,
            scheduling_strategy=self.scheduling_strategy,
            max_validation_tasks=self.max_validation_tasks,
            max_testing_tasks=self.max_testing_tasks,
            enable_dynamic_metrics=self.enable_dynamic_metrics,
            apply_research_corrections=self.apply_research_corrections
        )

        self.logger.info("Запуск симуляции...")
        total_time = simulator.simulate()
        self.logger.info(f"Симуляция завершена за {total_time:.2f} часов")
        return simulator

    def publish_report_to_jira(self, simulator: ProjectSimulator,
                               report_summary: str = None,
                               report_description: str = None,
                               update_existing: bool = True) -> str:
        if report_summary is None:
            report_summary = f"{self.mapping.report_summary_prefix} {datetime.now().strftime('%Y-%m-%d %H:%M')}"
        if report_description is None:
            report_description = simulator.get_report()

        issue_key = None
        if update_existing and self.project_key:
            jql = f'project = {self.project_key} AND summary ~ "{self.mapping.report_summary_prefix}*" ORDER BY created DESC'
            try:
                existing = self.jira.search_issues(jql, maxResults=1)
                if existing:
                    issue_key = existing[0].key
                    self.logger.info(f"Найден существующий отчет: {issue_key}. Обновляем...")
                    self.jira.issue(issue_key).update(fields={
                        'summary': report_summary,
                        'description': report_description
                    })
                    metrics = simulator.get_metrics_report()
                    self.jira.add_comment(issue_key, f"Обновление симуляции:\n{metrics}")
            except JIRAError as e:
                self.logger.warning(f"Не удалось найти/обновить существующий отчет: {e}")

        if not issue_key:
            if not self.project_key:
                raise ValueError("Невозможно создать задачу без project_key")
            issue_dict = {
                'project': {'key': self.project_key},
                'summary': report_summary,
                'description': report_description,
                'issuetype': {'name': self.mapping.report_issue_type},
                'labels': ['simulation_report']
            }
            try:
                new_issue = self.jira.create_issue(fields=issue_dict)
                issue_key = new_issue.key
                self.logger.info(f"Создан новый отчет: {issue_key}")
            except JIRAError as e:
                self.logger.error(f"Ошибка при создании задачи-отчета: {e}")
                raise

        try:
            custom_fields = {}
            self.jira.add_comment(issue_key, f"**Результаты симуляции:**\n"
                                             f"- Общее время: {simulator.current_time:.2f} часов\n"
                                             f"- Методология: {self.scheduling_strategy.value}\n"
                                             f"- Завершено задач: {len([t for t in simulator.tasks if t.completed])}/{len(simulator.tasks)}")
        except Exception as e:
            self.logger.warning(f"Не удалось добавить метрики в кастомные поля: {e}")

        return issue_key

    def full_integration_pipeline(self) -> Tuple[ProjectSimulator, str]:
        self.logger.info("=== Начало полного цикла интеграции ===")
        tasks = self.get_tasks_from_jira()
        developers = self.get_developers_from_jira()
        real_data = self.get_real_data_from_jira(tasks)

        simulator = ProjectSimulator(
            tasks=tasks,
            developers=developers,
            real_data=real_data,
            scheduling_strategy=self.scheduling_strategy,
            max_validation_tasks=self.max_validation_tasks,
            max_testing_tasks=self.max_testing_tasks,
            enable_dynamic_metrics=self.enable_dynamic_metrics,
            apply_research_corrections=self.apply_research_corrections
        )
        simulator.simulate()
        issue_key = self.publish_report_to_jira(simulator)
        self.logger.info(f"=== Интеграция завершена. Отчет: {issue_key} ===")
        return simulator, issue_key


if __name__ == "__main__":
    config = JiraMappingConfig(
        custom_skills_field="customfield_10001",
        custom_risk_factor_field="customfield_10002",
        custom_risk_impact_field="customfield_10003",
        custom_test_failure_rate_field="customfield_10004",
        custom_platform_field="customfield_10005",
        custom_model_id_field="customfield_10006",
    )

    integration = JiraIntegration(
        server="https://yarslavka.atlassian.net",
        username="yar.slav.ka@gmail.com",

        project_key="KAN",
        mapping_config=config,
        scheduling_strategy=SchedulingStrategy.PARALLEL,
        enable_dynamic_metrics=True,
        apply_research_corrections=True
    )
    simulator, report_key = integration.full_integration_pipeline()
    print(f"Симуляция завершена. Отчет: {report_key}")

    print("Модуль интеграции Jira готов. Настройте параметры подключения и вызовите full_integration_pipeline().")