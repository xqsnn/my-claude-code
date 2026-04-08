import uuid
from learn_agents import logger

class ShutdownComm:
    def __init__(self):
        self.shutdown_requests = {}
    
    
    def shutdown_request(self, sender: str, receiver: str):
        """
        关闭队友的请求
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        from learn_agents.team.message_bus import message_bus
        
        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"

        request_id = str(uuid.uuid4())[:8]
        message_bus.send_message(sender=sender,
                          receiver=receiver,
                          content=f"{receiver} shut down gracefully after receive this message",
                          msg_type="shutdown request",
                          addition={"request_id": request_id})
        self.shutdown_requests[request_id] = {"target": receiver, "status": "pending"}
        return f"shut down request {request_id} send to {receiver}, status: [pending]"

    def check_shutdown_status(self, receiver: str, request_id: str):
        """
        关闭队友后检查队友状态
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        
        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"
        if request_id not in self.shutdown_requests:
            return f"{request_id} is not exist"
        response = self.shutdown_requests[request_id]
        logger.info(f"-->{request_id} *{receiver}* shutdown status: *{response['status']}*")
        return f"*{receiver}* reply {request_id} shutdown: *{response['status']}*"

    def shutdown_response(self, sender: str, receiver: str, approve: bool, request_id: str):
        """
        关闭的响应
        """
        from learn_agents.team.team_manager import run_get_teammate_names
        from learn_agents.team.message_bus import message_bus
        teammates_names = run_get_teammate_names()
        if receiver not in teammates_names:
            return f"{receiver} is not exist"
        if request_id not in self.shutdown_requests:
            return f"{request_id} is not exist"
        status = "approved" if approve else "rejected"
        message_bus.send_message(sender=sender,
                          receiver=receiver,
                          content=status,
                          msg_type="shutdown response",
                          addition={"request_id": request_id})
        self.shutdown_requests[request_id]["status"] = status
        logger.info(f"-->shutdown response {request_id} send to {receiver}, status: {status}")
        return f"shutdown response {request_id} send to {receiver}, status: {status}"

shutdown_comm = ShutdownComm()