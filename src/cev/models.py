from pydantic import BaseModel, ConfigDict, Field, StrictInt

class Batch(BaseModel):
    model_config = ConfigDict(extra='forbid')
    period: StrictInt = Field(ge=0)
    useWh: list[StrictInt] = Field(min_length=10,max_length=10)
    source: str = 'GOLDEN_FIXTURE'

    def validated_values(self):
        if self.source not in ('SIMULATOR','GOLDEN_FIXTURE','DEMO_GENERATOR') or any(x<0 or x>5_000_000 for x in self.useWh):
            raise ValueError('Invalid source or meter bound (0..5,000,000 Wh)')
        return self.useWh

def validate_households(records):
    if len(records)!=10 or {r['household'] for r in records}!={f'H{i:02}' for i in range(1,11)}:
        raise ValueError('Exactly H01-H10, no duplicates or omissions')
    return [next(r['useWh'] for r in records if r['household']==f'H{i:02}') for i in range(1,11)]
