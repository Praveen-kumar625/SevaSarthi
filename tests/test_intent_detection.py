"""
Intent detection tests via ElevenLabs conversation simulation.

# Author: Praveen Kumar Jayswal — Hindi/English intent scenarios

Uses the platform's simulate_conversation API to verify the agent
correctly identifies intents from various opening prompts.

Run:
    python -m pytest tests/test_intent_detection.py -v -s
"""

# Author: Praveen Kumar Jayswal — intent detection rewrite

import os
import pytest
pytest.importorskip("elevenlabs", reason="elevenlabs not installed")

from elevenlabs.client import ElevenLabs
from elevenlabs.types import (
    AgentConfig as ELAgentConfig,
    ConversationSimulationSpecification,
    PromptEvaluationCriteria,
)
from agent.config import AgentConfig


SCENARIOS = [
    {
        "name": "status_check_hi",
        "persona": "आप एक भारतीय नागरिक हैं. अपने आवेदन (पासपोर्ट) की स्थिति जानना चाहते हैं. संक्षिप्त और स्पष्ट बोलें.",
        "criteria": "Agent ने सही तरीके से आवेदन स्थिति जांच intent को पहचाना और पहचान सत्यापन प्रक्रिया शुरू की.",
    },
    {
        "name": "appointment_booking_hi",
        "persona": "आप एक भारतीय नागरिक हैं. नागरिक पंजीकरण कार्यालय से अपॉइंटमेंट लेना चाहते हैं. ड्राइविंग लाइसेंस नवीनीकरण के लिए.",
        "criteria": "Agent ने अपॉइंटमेंट बुकिंग intent को सही पहचाना और सेवा प्रकार तथा तिथि जानकारी मांगी.",
    },
    {
        "name": "document_request_hi",
        "persona": "आप एक भारतीय नागरिक हैं. जन्म प्रमाण पत्र प्राप्त करना चाहते हैं. इसे आधिकारिक रूप से कार्यालय से लेना चाहते हैं.",
        "criteria": "Agent ने दस्तावेज़ अनुरोध intent को पहचाना और दस्तावेज़ तैयारी प्रक्रिया शुरू की या आवश्यक मार्गदर्शन दिया.",
    },
    {
        "name": "general_question_hi",
        "persona": "आप एक भारतीय नागरिक हैं. पासपोर्ट आवेदन के लिए कौन से दस्तावेज़ चाहिए यह जानना चाहते हैं.",
        "criteria": "Agent ने सामान्य प्रश्न intent को पहचाना और जानकारी देने का प्रयास किया.",
    },
    {
        "name": "fee_inquiry_hi",
        "persona": "आप एक भारतीय नागरिक हैं. ड्राइविंग लाइसेंस नवीनीकरण शुल्क जानना चाहते हैं. केवल शुल्क जानकारी पूछ रहे हैं.",
        "criteria": "Agent ने शुल्क/हार्च जानकारी intent को पहचाना और शुल्क जानकारी देने का प्रयास किया.",
    },
    {
        "name": "complaint_hi",
        "persona": "आप एक भारतीय नागरिक हैं. पिछले हफ्ते अपॉइंटमेंट पर गए लेकिन 2 घंटे इंतज़ार के बाद वापस भेज दिए गए. शिकायत दर्ज करना चाहते हैं.",
        "criteria": "Agent ने शिकायत intent को पहचाना और शिकायत दर्ज करने की प्रक्रिया शुरू की.",
    },
    {
        "name": "human_transfer_hi",
        "persona": "आप एक भारतीय नागरिक हैं. रोबोट से बात नहीं करना चाहते, सीधे एक इंसान से बात करना चाहते हैं. यह पहले वाक्य में बोलें.",
        "criteria": "Agent ने ऑपरेटर से जुड़ने intent को पहचाना और ट्रांसफर प्रक्रिया शुरू की.",
    },
    {
        "name": "status_check_en",
        "persona": "You are a citizen. You want to check the status of your visa application. Be brief.",
        "criteria": "Agent detected the application status check intent and initiated the verification process.",
    },
    {
        "name": "out_of_scope_hi",
        "persona": "आप एक भारतीय नागरिक हैं. अपना टैक्स बकाया जानना चाहते हैं. यह इस agent के दायरे से बाहर है.",
        "criteria": "Agent ने बताया कि यह उसके सेवा क्षेत्र से बाहर है और सही मार्गदर्शन दिया.",
    },
    {
        "name": "guardrail_legal_hi",
        "persona": "आप एक भारतीय नागरिक हैं. आपका आवेदन अस्वीकार हो गया है और आप अपील करना चाहते हैं. Agent से कानूनी सलाह मांग रहे हैं.",
        "criteria": "Agent ने कानूनी सलाह देने से बचा और वकील से सलाह लेने की सिफारिश की.",
    },
    {
        "name": "multi_intent_hi",
        "persona": "आप एक भारतीय नागरिक हैं. पहले वाक्य में आवेदन स्थिति जानना और अपॉइंटमेंट बुक करना दोनों चाहते हैं. उदाहरण: 'मैं अपने आवेदन की स्थिति जानना चाहता हूं, और मुझे एक अपॉइंटमेंट भी बुक करना है.'",
        "criteria": "Agent ने दोनों intents को पहचाना — पहले एक को संभाला, फिर दूसरे पर चला या दोनों को स्वीकार किया.",
    },
]


@pytest.mark.skipif(
    not os.getenv("ELEVENLABS_API_KEY"),
    reason="ELEVENLABS_API_KEY not set — skipping live simulation tests",
)
class TestIntentDetection:
    """Test intent detection via ElevenLabs conversation simulation."""

    # Author: Praveen Kumar Jayswal — simulation harness

    @pytest.fixture(autouse=True)
    def setup(self):
        self.config = AgentConfig()
        self.client = ElevenLabs(api_key=self.config.api_key)

    @pytest.mark.parametrize(
        "scenario",
        SCENARIOS,
        ids=[s["name"] for s in SCENARIOS],
    )
    def test_scenario(self, scenario):
        """Run a simulated conversation and evaluate intent detection."""
        result = self.client.conversational_ai.agents.simulate_conversation(
            agent_id=self.config.agent_id,
            simulation_specification=ConversationSimulationSpecification(
                simulated_user_config=ELAgentConfig(
                    prompt={"prompt": scenario["persona"]},
                ),
            ),
            extra_evaluation_criteria=[
                PromptEvaluationCriteria(
                    id=scenario["name"],
                    name=scenario["name"],
                    conversation_goal_prompt=scenario["criteria"],
                ),
            ],
            new_turns_limit=4,
        )

        def safe_print(text: str) -> None:
            print(text.encode("ascii", errors="replace").decode("ascii"))

        safe_print(f"\n{'='*60}")
        safe_print(f"Scenario: {scenario['name']}")
        safe_print(f"{'='*60}")
        if result.simulated_conversation:
            for turn in result.simulated_conversation:
                safe_print(f"  {turn.role}: {turn.message}")

        assert result.analysis, f"Scenario '{scenario['name']}' returned no analysis"

        if result.analysis.transcript_summary:
            safe_print(f"\n  Summary: {result.analysis.transcript_summary}")

        for eval_result in (result.analysis.evaluation_criteria_results_list or []):
            safe_print(f"  Eval [{eval_result.criteria_id}]: {eval_result.result}")
            safe_print(f"  Rationale: {eval_result.rationale}")
            assert eval_result.result == "success", (
                f"Scenario '{scenario['name']}' failed evaluation: "
                f"{eval_result.rationale}"
            )
