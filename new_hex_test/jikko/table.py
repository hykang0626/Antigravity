from datetime import datetime
from enum import IntEnum
from dataclasses import dataclass, field
from typing import List

    
class ReturnCode(IntEnum):
    OK = 0xA0
    NOFUND_CMD = 0xF1
    ARGC_ERR = 0xF2



@dataclass
class ProtocolUART:
    instruction: int
    parm_len: int
    parm: List[int] = field(default_factory=list)

    def __post_init__(self):
        if not (0 <= self.instruction <= 0xFF):
            raise ValueError("instruction must be 0~255")

        if self.parm_len > 100:
            raise ValueError("parm_len must be <= 100")

      
        for b in self.parm:
            if not 0 <= b <= 0xFF:
                raise ValueError("parm values must be 0~255")

