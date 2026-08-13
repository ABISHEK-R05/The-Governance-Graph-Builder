from setuptools import setup, find_packages

setup(
    name="agenttrace",
    version="0.1.0",
    description="Python SDK for AgentTrace AI Governance Observability",
    author="AgentTrace Team",
    packages=find_packages(),
    install_requires=[
        "requests>=2.25.0"
    ],
    python_requires=">=3.8",
)
