from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import mysql.connector
from mysql.connector import Error
from contextlib import contextmanager

app = FastAPI(title="API Tienda de Productos", version="1.0.0")

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuración de la base de datos
DB_CONFIG = {
    "host": "caboose.proxy.rlwy.net",
    "port": 43751,
    "user": "root",
    "password": "gzGmMybpEUnAsvoNuOeUWzefhUjDjIN",
    "database": "railway"
}

# Context manager para conexiones
@contextmanager
def get_db_connection():
    connection = None
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        yield connection
    except Error as e:
        raise HTTPException(status_code=500, detail=f"Error de conexión: {str(e)}")
    finally:
        if connection and connection.is_connected():
            connection.close()

# Modelos Pydantic
class ProductoBase(BaseModel):
    nom_pro: str
    pre_pro: float
    id_uni: int
    id_marca: int
    id_cat: int
    stk_pro: int
    estado: str = "1"

class ProductoCreate(ProductoBase):
    pass

class ProductoUpdate(BaseModel):
    nom_pro: Optional[str] = None
    pre_pro: Optional[float] = None
    id_uni: Optional[int] = None
    id_marca: Optional[int] = None
    id_cat: Optional[int] = None
    stk_pro: Optional[int] = None
    estado: Optional[str] = None

class Producto(ProductoBase):
    id_pro: int
    
    class Config:
        from_attributes = True

class ProductoDetallado(BaseModel):
    id_pro: int
    nom_pro: str
    pre_pro: float
    stk_pro: int
    estado: str
    unidad: str
    marca: str
    categoria: str

class Unidad(BaseModel):
    id_uni: int
    nom_uni: str

class Marca(BaseModel):
    id_marca: int
    nom_marca: str

class Categoria(BaseModel):
    id_cat: int
    nom_cat: str

# ==================== ENDPOINTS DE PRODUCTOS ====================

@app.get("/")
def read_root():
    return {"message": "API de Tienda de Productos", "version": "1.0.0"}

@app.get("/productos", response_model=List[ProductoDetallado])
def get_productos():
    """Obtener todos los productos con información detallada"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT 
                p.id_pro,
                p.nom_pro,
                p.pre_pro,
                p.stk_pro,
                p.estado,
                u.nom_uni as unidad,
                m.nom_marca as marca,
                c.nom_cat as categoria
            FROM tienda_productos p
            LEFT JOIN tienda_unidades u ON p.id_uni = u.id_uni
            LEFT JOIN tienda_marcas m ON p.id_marca = m.id_marca
            LEFT JOIN tienda_categorias c ON p.id_cat = c.id_cat
            WHERE p.estado = '1'
            ORDER BY p.id_pro DESC
        """
        cursor.execute(query)
        productos = cursor.fetchall()
        cursor.close()
        return productos

@app.get("/productos/{producto_id}", response_model=ProductoDetallado)
def get_producto(producto_id: int):
    """Obtener un producto por ID"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT 
                p.id_pro,
                p.nom_pro,
                p.pre_pro,
                p.stk_pro,
                p.estado,
                u.nom_uni as unidad,
                m.nom_marca as marca,
                c.nom_cat as categoria
            FROM tienda_productos p
            LEFT JOIN tienda_unidades u ON p.id_uni = u.id_uni
            LEFT JOIN tienda_marcas m ON p.id_marca = m.id_marca
            LEFT JOIN tienda_categorias c ON p.id_cat = c.id_cat
            WHERE p.id_pro = %s
        """
        cursor.execute(query, (producto_id,))
        producto = cursor.fetchone()
        cursor.close()
        
        if not producto:
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        return producto

@app.post("/productos", response_model=Producto, status_code=201)
def create_producto(producto: ProductoCreate):
    """Crear un nuevo producto"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        query = """
            INSERT INTO tienda_productos 
            (nom_pro, pre_pro, id_uni, id_marca, id_cat, stk_pro, estado)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        values = (
            producto.nom_pro,
            producto.pre_pro,
            producto.id_uni,
            producto.id_marca,
            producto.id_cat,
            producto.stk_pro,
            producto.estado
        )
        cursor.execute(query, values)
        conn.commit()
        producto_id = cursor.lastrowid
        cursor.close()
        
        return {**producto.dict(), "id_pro": producto_id}

@app.put("/productos/{producto_id}", response_model=Producto)
def update_producto(producto_id: int, producto: ProductoUpdate):
    """Actualizar un producto existente"""
    with get_db_connection() as conn:
        # Verificar si existe
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM tienda_productos WHERE id_pro = %s", (producto_id,))
        existing = cursor.fetchone()
        
        if not existing:
            cursor.close()
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        
        # Preparar datos para actualizar
        update_data = producto.dict(exclude_unset=True)
        if not update_data:
            cursor.close()
            raise HTTPException(status_code=400, detail="No hay datos para actualizar")
        
        # Construir query dinámicamente
        set_clause = ", ".join([f"{key} = %s" for key in update_data.keys()])
        query = f"UPDATE tienda_productos SET {set_clause} WHERE id_pro = %s"
        values = list(update_data.values()) + [producto_id]
        
        cursor.execute(query, values)
        conn.commit()
        
        # Obtener producto actualizado
        cursor.execute("SELECT * FROM tienda_productos WHERE id_pro = %s", (producto_id,))
        updated = cursor.fetchone()
        cursor.close()
        
        return updated

@app.delete("/productos/{producto_id}")
def delete_producto(producto_id: int):
    """Eliminar un producto (borrado lógico)"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE tienda_productos SET estado = '0' WHERE id_pro = %s",
            (producto_id,)
        )
        
        if cursor.rowcount == 0:
            cursor.close()
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        
        conn.commit()
        cursor.close()
        return {"message": "Producto eliminado correctamente"}

# ==================== ENDPOINTS DE UNIDADES ====================

@app.get("/unidades", response_model=List[Unidad])
def get_unidades():
    """Obtener todas las unidades"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM tienda_unidades ORDER BY nom_uni")
        unidades = cursor.fetchall()
        cursor.close()
        return unidades

# ==================== ENDPOINTS DE MARCAS ====================

@app.get("/marcas", response_model=List[Marca])
def get_marcas():
    """Obtener todas las marcas"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM tienda_marcas ORDER BY nom_marca")
        marcas = cursor.fetchall()
        cursor.close()
        return marcas

# ==================== ENDPOINTS DE CATEGORÍAS ====================

@app.get("/categorias", response_model=List[Categoria])
def get_categorias():
    """Obtener todas las categorías"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM tienda_categorias ORDER BY nom_cat")
        categorias = cursor.fetchall()
        cursor.close()
        return categorias

# ==================== ENDPOINTS ADICIONALES ====================

@app.get("/productos/buscar/{termino}")
def buscar_productos(termino: str):
    """Buscar productos por nombre"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT 
                p.id_pro,
                p.nom_pro,
                p.pre_pro,
                p.stk_pro,
                p.estado,
                u.nom_uni as unidad,
                m.nom_marca as marca,
                c.nom_cat as categoria
            FROM tienda_productos p
            LEFT JOIN tienda_unidades u ON p.id_uni = u.id_uni
            LEFT JOIN tienda_marcas m ON p.id_marca = m.id_marca
            LEFT JOIN tienda_categorias c ON p.id_cat = c.id_cat
            WHERE p.nom_pro LIKE %s AND p.estado = '1'
        """
        cursor.execute(query, (f"%{termino}%",))
        productos = cursor.fetchall()
        cursor.close()
        return productos

@app.get("/productos/categoria/{categoria_id}")
def get_productos_por_categoria(categoria_id: int):
    """Obtener productos por categoría"""
    with get_db_connection() as conn:
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT 
                p.id_pro,
                p.nom_pro,
                p.pre_pro,
                p.stk_pro,
                p.estado,
                u.nom_uni as unidad,
                m.nom_marca as marca,
                c.nom_cat as categoria
            FROM tienda_productos p
            LEFT JOIN tienda_unidades u ON p.id_uni = u.id_uni
            LEFT JOIN tienda_marcas m ON p.id_marca = m.id_marca
            LEFT JOIN tienda_categorias c ON p.id_cat = c.id_cat
            WHERE p.id_cat = %s AND p.estado = '1'
        """
        cursor.execute(query, (categoria_id,))
        productos = cursor.fetchall()
        cursor.close()
        return productos

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)