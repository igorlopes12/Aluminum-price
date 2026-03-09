import os

# Disable CrewAI/OpenTelemetry export in this process.
os.environ.setdefault("OTEL_SDK_DISABLED", "true")
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("CREWAI_DISABLE_TRACKING", "true")

from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, after_kickoff, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from crewai_tools import SerperDevTool
from aluminum_price.tools.aluminum_price_tool import AluminumPriceTool
from aluminum_price.models import DashboardData
from aluminum_price.generate_dashboard import render_dashboard
# If you want to run a snippet of code before or after the crew starts,
# you can use the @before_kickoff and @after_kickoff decorators
# https://docs.crewai.com/concepts/crews#example-crew-class-with-decorators

llm = LLM(
    model="openai/gpt-4o",
    api_key=os.getenv("OPENAI_API_KEY")
)

@CrewBase
class AluminumPrice():
    """AluminumPrice crew"""

    agents: list[BaseAgent]
    tasks: list[Task]

    @agent
    def news_collector(self) -> Agent:
        return Agent(
            config=self.agents_config['news_collector'], # type: ignore[index]
            tools=[SerperDevTool()],
            llm=llm,
            verbose=True
        )

    @agent
    def impact_analyzer(self) -> Agent:
        return Agent(
            config=self.agents_config['impact_analyzer'], # type: ignore[index]
            llm=llm,
            verbose=True
        )

    @agent
    def price_tracker(self) -> Agent:
        return Agent(
            config=self.agents_config['price_tracker'], # type: ignore[index]
            tools=[AluminumPriceTool()],
            llm=llm,
            verbose=True
        )

    @agent
    def report_writer(self) -> Agent:
        return Agent(
            config=self.agents_config['report_writer'], # type: ignore[index]
            llm=llm,
            verbose=True
        )

    @agent
    def dashboard_builder(self) -> Agent:
        return Agent(
            config=self.agents_config['dashboard_builder'],
            llm=llm,
            verbose=True
        )

    @task
    def collect_aluminum_news(self) -> Task:
        return Task(
            config=self.tasks_config['collect_aluminum_news'], # type: ignore[index]
        )

    @task
    def analyze_news_impact(self) -> Task:
        return Task(
            config=self.tasks_config['analyze_news_impact'], # type: ignore[index]
        )

    @task
    def track_aluminum_prices(self) -> Task:
        return Task(
            config=self.tasks_config['track_aluminum_prices'], # type: ignore[index]
        )

    @task
    def write_executive_report(self) -> Task:
        return Task(
            config=self.tasks_config['write_executive_report'], # type: ignore[index]
            output_file='aluminum_report.md'
        )

    @task
    def build_dashboard(self) -> Task:
        return Task(
            config=self.tasks_config['build_dashboard'],
            output_pydantic=DashboardData,
        )

    @after_kickoff
    def render_html_dashboard(self, result):
        dashboard_task_output = next(
            (t for t in result.tasks_output if t.pydantic and isinstance(t.pydantic, DashboardData)),
            None,
        )
        if dashboard_task_output:
            html = render_dashboard(dashboard_task_output.pydantic.model_dump())
            with open("aluminum_dashboard.html", "w", encoding="utf-8") as f:
                f.write(html)
            print("Dashboard: aluminum_dashboard.html")
        else:
            print("WARNING: Dashboard data not found in task output - skipping HTML render")
        return result

    @crew
    def crew(self) -> Crew:
        """Creates the AluminumPrice crew"""

        return Crew(
            agents=self.agents,
            tasks=self.tasks, 
            process=Process.sequential,
            verbose=True,
            
        )