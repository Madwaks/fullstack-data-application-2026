from pydantic import BaseModel, Field, ConfigDict, EmailStr

class UserCreate(BaseModel):
    password: str = Field( min_length=12, max_length=128)  # Mot de passe en clair (non haché)
    email : EmailStr
    display_name : str
    
class UserRead(BaseModel):
    id : int
    email : EmailStr
    display_name : str
    model_config = ConfigDict(from_attributes=True)
    role: str
    
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int  
    