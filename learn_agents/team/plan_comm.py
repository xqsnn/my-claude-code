import uuid
from learn_agents import logger


class PlanComm:
    def __init__(self):
        self.plan_requests  = {}

    def plan_request(self, sender: str, receiver: str, content: str):
        """
        向leader申请批准
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        from learn_agents.team.message_bus import message_bus

        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"

        request_id = str(uuid.uuid4())[:8]
        message_bus.send_message(sender=sender,
                                 receiver=receiver,
                                 content=content,
                                 msg_type="plan request",
                                 addition={"request_id": request_id})
        self.plan_requests[request_id] = {"target": receiver, "status": "pending"}
        return f"plan request {request_id} send to {receiver}, status: [pending]"

    def check_plan_status(self, receiver: str, request_id: str):
        """
        送审后查询审核状态
        """
        from learn_agents.team.team_manager import run_get_teammate_names

        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"
        if request_id not in self.plan_requests:
            return f"{request_id} is not exist"
        response = self.plan_requests[request_id]
        logger.info(f"-->{request_id} *{receiver}* plan status: *{response['status']}*")
        return f"{request_id} *{receiver}* reply plan status: *{response['status']}*"

    def plan_response(self, sender: str, receiver: str, approve: bool, request_id: str):
        """
        评估后回应审批
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        from learn_agents.team.message_bus import message_bus
        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"
        if request_id not in self.plan_requests:
            return f"{request_id} is not exist"
        status = "approved" if approve else "rejected"
        message_bus.send_message(sender=sender,
                                 receiver=receiver,
                                 content=status,
                                 msg_type="plan response",
                                 addition={"request_id": request_id})
        self.plan_requests[request_id]["status"] = status
        logger.info(f"-->plan response {request_id} send to {receiver}, status: {status}")
        return f"plan response {request_id} send to {receiver}, status: {status}"

plan_comm = PlanComm()